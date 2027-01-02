import pg from 'pg'

const { IDENTITY_HOST, IDENTITY_PASSWORD, IDENTITY_DATABASE = 'neondb' } = process.env
if (!IDENTITY_HOST || !IDENTITY_PASSWORD) throw Error('Missing issuer database configuration')

const pool = new pg.Pool({
  host: IDENTITY_HOST, user:'aiops_issuer', password:IDENTITY_PASSWORD, database:IDENTITY_DATABASE,
  ssl: {rejectUnauthorized:true}, enableChannelBinding:true, max:3, idleTimeoutMillis:20000,
  connectionTimeoutMillis:10000, statement_timeout:8000, application_name:'aiops-issuer',
})
pool.on('error', () => console.warn('Identity database connection closed'))
const run = (sql,args) => pool.query(sql,args)
export async function ready() {
  await run('SELECT 1 FROM identity_store.objects LIMIT 1')
  await run('SELECT 1 FROM identity_store.attempts LIMIT 1')
}

// Throttle before expensive password hashing, including across restarts.
export async function attempt(account) {
  const result = await run(`INSERT INTO identity_store.attempts AS a (account,hits) VALUES ($1,1)
    ON CONFLICT(account) DO UPDATE SET
      hits=CASE WHEN a.since <= now()-interval '1 minute' THEN 1 ELSE a.hits+1 END,
      since=CASE WHEN a.since <= now()-interval '1 minute' THEN now() ELSE a.since END
    WHERE a.hits<8 OR a.since <= now()-interval '1 minute' RETURNING hits`,[account])
  return result.rowCount === 1
}
export async function acceptStep(account,step) {
  const result = await run(`UPDATE identity_store.attempts SET last_step=$2
    WHERE account=$1 AND last_step < $2`,[account,step])
  return result.rowCount === 1
}

export class Adapter {
  constructor(kind) { this.kind = kind }
  async upsert(id, payload, expiresIn) {
    const lifetime = Number.isFinite(expiresIn) ? Math.ceil(expiresIn) : 900
    await run(`INSERT INTO identity_store.objects AS current (kind,id,content,expires)
      VALUES ($1,$2,$3,now()+make_interval(secs=>$4))
      ON CONFLICT(kind,id) DO UPDATE SET content=excluded.content, expires=excluded.expires
      WHERE NOT (current.content ? 'consumed')`,[this.kind,id,payload,lifetime])
    if (this.kind === 'Interaction')
      await run('DELETE FROM identity_store.objects WHERE expires<=now()')
  }
  async lookup(clause, value) {
    const found = await run(`SELECT content FROM identity_store.objects
      WHERE kind=$1 AND expires>now() AND ${clause}=$2 LIMIT 1`, [this.kind,value])
    return found.rows[0]?.content
  }
  find(id) { return this.lookup('id',id) }
  findByUid(uid) { return this.lookup("content->>'uid'",uid) }
  findByUserCode(code) { return this.lookup("content->>'userCode'",code) }
  async consume(id) {
    const result=await run(`UPDATE identity_store.objects SET content=content ||
      jsonb_build_object('consumed',floor(extract(epoch FROM now()))::bigint)
      WHERE kind=$1 AND id=$2 AND expires>now() AND NOT (content ? 'consumed')`,[this.kind,id])
    if (result.rowCount !== 1) throw Error('Code no longer valid')
  }
  async destroy(id) {
    await run('DELETE FROM identity_store.objects WHERE kind=$1 AND id=$2',[this.kind,id])
  }
  async revokeByGrantId(grant) {
    await run("DELETE FROM identity_store.objects WHERE content->>'grantId'=$1",[grant])
  }
}

export const passkeyRepository = {
  async read(id) {
    const r=await run("SELECT content FROM identity_store.objects WHERE kind='DeviceKeys' AND id=$1",[id])
    return r.rows[0]?.content || {version:'empty',keys:[]}
  },
  async save(id,expected,state) {
    const result=expected==='empty'
      ? await run(`INSERT INTO identity_store.objects(kind,id,content,expires)
          VALUES('DeviceKeys',$1,$2,'infinity') ON CONFLICT DO NOTHING`,[id,state])
      : await run(`UPDATE identity_store.objects SET content=$2
          WHERE kind='DeviceKeys' AND id=$1 AND content->>'version'=$3`,[id,state,expected])
    return result.rowCount===1
  },
  async rotate(id,version) {
    await run(`INSERT INTO identity_store.objects(kind,id,content,expires)
      VALUES('DeviceKeys',$1,$2,'infinity')
      ON CONFLICT(kind,id) DO UPDATE SET content=excluded.content`,[id,{version,keys:[]}])
  },
  async put(id,payload,lifetime) {
    await run(`INSERT INTO identity_store.objects(kind,id,content,expires)
      VALUES('DeviceCeremony',$1,$2,now()+make_interval(secs=>$3))`,[id,payload,lifetime])
  },
  async take(id) {
    const r=await run(`DELETE FROM identity_store.objects WHERE kind='DeviceCeremony'
      AND id=$1 AND expires>now() RETURNING content`,[id])
    return r.rows[0]?.content
  }
}
