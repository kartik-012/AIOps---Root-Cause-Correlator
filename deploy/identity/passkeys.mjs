import {createHash,randomBytes} from 'node:crypto'
import {
  generateRegistrationOptions, verifyRegistrationResponse,
  generateAuthenticationOptions, verifyAuthenticationResponse,
} from '@simplewebauthn/server'

const nonce=()=>randomBytes(32).toString('base64url')
const sha=s=>createHash('sha256').update(s).digest('base64url')
function requireValid(condition) {
  if (!condition) throw Error('Passkey verification failed')
}

// No usernames, passwords or OTP seeds are put into a ceremony or credential record.
export function ceremonies({issuer,repository,accounts,authenticate}) {
  const rpID=new URL(issuer).hostname
  const binding=a=>sha(JSON.stringify([issuer,a.subject,a.digest]))
  const accountFor=id=>[...accounts.values()].find(a=>binding(a)===id)
  async function begin(uid,body) {
    const {action,username,password,code}=body
    requireValid(['enroll','authenticate','revoke'].includes(action))
    requireValid(typeof username==='string' && typeof password==='string' && password.length<=256)
    const sub=await authenticate(new URLSearchParams({username,password,code:code||''}),action!=='authenticate')
    const account=accounts.get(username)
    requireValid(sub && sub===account?.subject)
    const owner=binding(account)
    if (action==='revoke') {
      await repository.rotate(owner,nonce())
      return {revoked:true}
    }
    const state=await repository.read(owner)
    const credentials=state.keys.map(({id})=>({id}))
    const ticket=nonce()
    let options
    if (action==='enroll') {
      requireValid(credentials.length < 5)
      options=await generateRegistrationOptions({
        rpID,rpName:'AIOps Identity',userName:username,userID:Buffer.from(owner,'base64url'),
        timeout:90000,attestationType:'none',excludeCredentials:credentials,
        authenticatorSelection:{userVerification:'required',residentKey:'preferred'}
      })
    } else {
      requireValid(credentials.length>0)
      options=await generateAuthenticationOptions({
        rpID,timeout:90000,userVerification:'required',allowCredentials:credentials
      })
    }
    await repository.put(sha(ticket),{uid,action,owner,version:state.version,challenge:options.challenge},120)
    return {options,ticket}
  }

  async function finish(uid,{ticket,credential}) {
    requireValid(typeof ticket==='string' && ticket.length===43)
    const flow=await repository.take(sha(ticket))
    requireValid(flow?.uid===uid && accountFor(flow.owner))
    const {owner,version,action}=flow
    const state=await repository.read(owner)
    requireValid(version===state.version && typeof credential?.id==='string')
    const check={response:credential,expectedChallenge:flow.challenge,
      expectedOrigin:issuer,expectedRPID:rpID,requireUserVerification:true}
    if (action==='enroll') {
      const result=await verifyRegistrationResponse(check)
      requireValid(result.verified && result.registrationInfo.userVerified)
      const c=result.registrationInfo.credential
      requireValid(c.id===credential.id && state.keys.length<5 && !state.keys.some(k=>k.id===c.id))
      state.keys.push({id:c.id,publicKey:Buffer.from(c.publicKey).toString('base64url'),
        counter:c.counter,created:new Date().toISOString()})
    } else {
      requireValid(action==='authenticate')
      const item=state.keys.find(c=>c.id===credential.id)
      const handle=credential.response?.userHandle
      requireValid(item && (handle==null || handle===owner))
      const result=await verifyAuthenticationResponse({...check,
        credential:{...item,publicKey:Buffer.from(item.publicKey,'base64url')}})
      requireValid(result.verified && result.authenticationInfo.userVerified)
      item.counter=result.authenticationInfo.newCounter
    }
    // A concurrent revocation or sign-in invalidates this ceremony.
    const next=nonce()
    requireValid(await repository.save(owner,version,{version:next,keys:state.keys}))
    const grant=nonce()
    await repository.put(sha(grant),{uid,owner,version:next,action:'grant',enrolled:action==='enroll'},30)
    return {grant}
  }

  async function redeem(uid,grant) {
    requireValid(typeof grant==='string' && grant.length===43)
    const flow=await repository.take(sha(grant))
    requireValid(flow?.uid===uid && flow.action==='grant')
    const account=accountFor(flow.owner)
    requireValid(account && (await repository.read(flow.owner)).version===flow.version)
    return {accountId:account.subject,amr:flow.enrolled?['pwd','otp','mfa']:['pwd','mfa']}
  }
  return {begin,finish,redeem}
}
