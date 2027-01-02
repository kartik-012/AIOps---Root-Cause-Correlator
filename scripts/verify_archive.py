"""Round-trip the encrypted archive in a private, disposable Docker cluster."""
from pathlib import Path
from tempfile import TemporaryDirectory

import secrets
import audit_archive
import recovery
from check_release import isolated_database, docker


def main():
    with isolated_database() as (_, instance, _, _), TemporaryDirectory() as folder:
        assert instance.startswith("aiops-check-")
        recovery.CONTAINER = instance
        recovery.STORE = Path(folder)/"archives"
        recovery.KEY = Path(folder)/"separate.key"
        docker("exec","-i",instance,"psql","-U","postgres","-v","ON_ERROR_STOP=1",
               input="""CREATE ROLE migrator LOGIN SUPERUSER;
               CREATE DATABASE aiops WITH TEMPLATE postgres OWNER migrator;""")
        recovery.sql("aiops", """
          INSERT INTO workspace_users(username,role,password_hash,active,totp_secret)
            VALUES ('paused','operator','disabled',false,'test-marker');
          INSERT INTO workspace_sessions(digest,username,expires_at)
            VALUES (repeat('1',64),'paused',now()+interval '1 hour');
          INSERT INTO workspace_actions(id,payload,expires_at) VALUES
            ('case:v1:test','{"note":"It''s reviewed","signal":"東京"}','infinity'),
            ('receipt:v1:test','{"version":2}',now()+interval '7 days'),
            ('temporary','{"approval":true}',now()+interval '5 minutes');
          INSERT INTO incidents(id,timestamp_start,root_cause_type,confidence_at_detection,
            is_multi_root_cause,was_false_positive,tenant_id,environment,anomaly_signature,created_at)
          VALUES(gen_random_uuid(),now(),'cpu_spike',0.83,false,false,'test','local',
            ARRAY[1,0,1,0,1,0,1]::vector,now());
          INSERT INTO incident_activity(incident_id,version,actor,kind,phase,note)
            SELECT id,1,'paused','note','open','decision' FROM incidents;
          CREATE TABLE kafka_records(id bigserial PRIMARY KEY, payload jsonb, handled_at timestamptz);
          INSERT INTO kafka_records(payload,handled_at) VALUES ('{"synthetic":true}',now());
          INSERT INTO workspace_audit(actor,action,outcome) VALUES ('paused','login','denied')
        """)
        key = secrets.token_bytes(32)
        archive = Path(folder)/"history.jsonl"
        recovery.sql("aiops", """INSERT INTO workspace_audit(actor,action,subject,outcome)
            VALUES ('paused','incident.correct','private-case','ok')""")
        head, count = audit_archive.export(archive,audit_archive.ZERO,key)
        assert count==1 and (head,1)==audit_archive.export(archive,head,key)
        recovery.sql("aiops", """INSERT INTO workspace_audit(actor,action,subject,outcome)
            VALUES ('other','incident.accept','private-case','ok')""")
        head, count = audit_archive.export(archive,head,key)
        assert count==2
        data = archive.read_bytes()
        assert not any(text in data for text in (b"private-case",b"paused",b"test-marker"))
        changed = Path(folder)/"changed.jsonl"
        for altered in [data.replace(b"correct",b"capture"),data.splitlines(keepends=True)[0]]:
            changed.write_bytes(altered)
            try:
                audit_archive.verify(changed,head)
            except ValueError:
                pass
            else:
                raise AssertionError("Altered archive accepted")
        assert len(recovery.durable("aiops"))==2
        path = recovery.backup()
        assert b"test-marker" not in path.read_bytes()
        recovery.restore(path, False)
        recovery.sql("aiops","DELETE FROM workspace_audit")
        assert len(audit_archive.verify(archive,head))==2
        print("Audit export, duplicate suppression, modification, truncation and source expiry verified")


if __name__ == "__main__":
    main()
