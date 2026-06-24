(function(){
  const toggle = document.querySelector('[data-menu-toggle]');
  const nav = document.querySelector('[data-site-nav]');
  const header = document.querySelector('[data-header]');
  const userMenus = Array.from(document.querySelectorAll('.user-menu'));

  function closeNav(){ if(nav) nav.classList.remove('open'); }
  function closeUserMenus(except){ userMenus.forEach(menu => { if(menu !== except) menu.removeAttribute('open'); }); }

  if(toggle && nav){
    toggle.addEventListener('click',(event)=>{
      event.stopPropagation();
      nav.classList.toggle('open');
      closeUserMenus();
    });
  }

  userMenus.forEach(menu => {
    const summary = menu.querySelector('summary');
    if(summary){
      summary.addEventListener('click', (event)=>{
        event.stopPropagation();
        const willOpen = !menu.open;
        closeUserMenus(menu);
        if(willOpen) closeNav();
      });
    }
    menu.addEventListener('click', event => event.stopPropagation());
  });

  document.addEventListener('click', (event)=>{
    if(nav && !nav.contains(event.target) && toggle && !toggle.contains(event.target)) closeNav();
    if(!event.target.closest('.user-menu')) closeUserMenus();
  });

  document.addEventListener('keydown', (event)=>{
    if(event.key === 'Escape'){
      closeNav();
      closeUserMenus();
    }
  });

  const onScroll=()=>{if(!header)return; header.classList.toggle('is-scrolled', window.scrollY>18)};
  onScroll(); window.addEventListener('scroll',onScroll,{passive:true});

  document.querySelectorAll('a[href^="#"], a[href^="/#"]').forEach(a=>{
    a.addEventListener('click',()=>{ closeNav(); closeUserMenus(); });
  });

  document.querySelectorAll('form[data-confirm]').forEach(form=>{
    form.addEventListener('submit',(event)=>{
      const message = form.getAttribute('data-confirm') || 'آیا مطمئن هستید؟';
      if(!confirm(message)) event.preventDefault();
    });
  });

  document.querySelectorAll('input[type="number"][max]').forEach(input=>{
    input.addEventListener('input',()=>{
      const max = Number(input.getAttribute('max'));
      const value = Number(input.value || 0);
      if(max >= 0 && value > max) input.value = String(max);
    });
  });
})();
