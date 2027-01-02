'use strict'
const panel=document.querySelector('#devices')
const form=document.querySelector('form')
const statusText=panel.querySelector('[role=status]')
const supported=window.PublicKeyCredential?.parseRequestOptionsFromJSON &&
  window.PublicKeyCredential?.parseCreationOptionsFromJSON && PublicKeyCredential.prototype.toJSON
panel.hidden=false
if(!supported){
  for (const button of panel.querySelectorAll('[data-action]:not([data-action=revoke])')) button.hidden=true
  statusText.textContent='Use an authenticator code on this browser.'
}
async function send(body){
  const response=await fetch(location.pathname,{method:'POST',credentials:'same-origin',redirect:'error',
    headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  if(!response.ok) throw Error('Check your details and start again with a fresh code if needed.')
  return response.json()
}
let busy=false
for (const button of panel.querySelectorAll('button')){
  button.addEventListener('click',async()=>{
    if(busy) return
    const action=button.dataset.action
    const code=form.elements.code
    if(!form.elements.username.reportValidity()||!form.elements.password.reportValidity()||
       (action!=='authenticate'&&!code.reportValidity()))return
    if(action==='revoke'&&!confirm('Remove every passkey for this account on this sign-in service?'))return
    busy=true
    for(const b of document.querySelectorAll('button')) b.disabled=true
    try{
      statusText.textContent='Checking your sign-in details…'
      const {options,ticket,revoked}=await send({action,username:form.elements.username.value,
        password:form.elements.password.value,code:action==='authenticate'?'':code.value})
      code.value=''
      if(revoked){
        form.reset()
        statusText.textContent='Passkeys removed. Use a new authenticator code to continue.'
        return
      }
      const create=action==='enroll'
      statusText.textContent='Verify on your device to continue.'
      const result=await (create
        ? navigator.credentials.create({publicKey:PublicKeyCredential.parseCreationOptionsFromJSON(options)})
        : navigator.credentials.get({publicKey:PublicKeyCredential.parseRequestOptionsFromJSON(options)}))
      const {grant}=await send({action:'finish',ticket,credential:result.toJSON()})
      const complete=document.createElement('form')
      complete.method='post'
      const input=document.createElement('input')
      input.type='hidden'
      input.name='device_grant'
      input.value=grant
      complete.append(input)
      document.body.append(complete)
      complete.submit()
    }catch{
      statusText.textContent='Device verification did not finish. Use an enrolled passkey or continue with a fresh authenticator code.'
    }finally{
      busy=false
      for(const b of document.querySelectorAll('button')) b.disabled=false
    }
  })
}
