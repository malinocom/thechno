(function(){
  document.querySelectorAll('form[data-confirm]').forEach(form=>{
    form.addEventListener('submit',e=>{ if(!confirm(form.dataset.confirm || 'آیا مطمئن هستید؟')) e.preventDefault(); });
  });
  const btn=document.querySelector('[data-admin-toggle]');
  const sidebar=document.querySelector('[data-admin-sidebar]');
  const backdrop=document.querySelector('[data-admin-backdrop]');
  const close=()=>{sidebar&&sidebar.classList.remove('open');backdrop&&backdrop.classList.remove('open')};
  if(btn&&sidebar&&backdrop){btn.addEventListener('click',()=>{sidebar.classList.add('open');backdrop.classList.add('open')});backdrop.addEventListener('click',close);}
})();
