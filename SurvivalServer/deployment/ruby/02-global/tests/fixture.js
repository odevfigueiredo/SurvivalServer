let session={username:'admin',role:'admin'};
function showPage(page){document.querySelectorAll('.page').forEach(x=>x.classList.toggle('active',x.id==='page-'+page));document.querySelectorAll('[data-page]').forEach(x=>x.classList.toggle('active',x.dataset.page===page));document.querySelector('#crumb').textContent=document.querySelector(`[data-page="${page}"]`)?.textContent.trim()||page;document.querySelector('#sidebar').classList.remove('open');}
document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>showPage(b.dataset.page));
document.querySelector('#menuBtn').onclick=()=>document.querySelector('#sidebar').classList.toggle('open');
document.querySelector('#uploadButton').onclick=()=>document.querySelector('#uploadModal').hidden=false;
document.querySelector('#closeUpload').onclick=()=>document.querySelector('#uploadModal').hidden=true;
document.querySelector('#passwordOpen').onclick=()=>document.querySelector('#passwordDialog').showModal();
document.querySelector('#logout').onclick=()=>{session=null;document.querySelector('#shell').hidden=true;document.querySelector('#loginScreen').hidden=false;};
document.querySelector('#loginForm').onsubmit=ev=>{ev.preventDefault();session={username:'admin',role:'admin'};document.querySelector('#shell').hidden=false;document.querySelector('#loginScreen').hidden=true;};
document.querySelectorAll('.fixture-edit').forEach(b=>b.onclick=()=>{const form=document.createElement('form');form.className='plan-editor';const t=document.createElement('textarea');t.value='Texto de teste';form.append(t);b.before(form);b.hidden=true});
