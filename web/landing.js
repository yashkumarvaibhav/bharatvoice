{
  const nav = document.getElementById('nav');
  const onScroll = () => nav.classList.toggle('solid', scrollY > innerHeight * .7);
  addEventListener('scroll', onScroll, {passive:true}); onScroll();

  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); if (e.target.id === 'steps') e.target.style.setProperty('--p', 1); io.unobserve(e.target); } }), {threshold:.18});
  document.querySelectorAll('.rv').forEach(el => io.observe(el));

  // magnetic buttons
  document.querySelectorAll('.mag').forEach(b => {
    b.addEventListener('pointermove', e => { const r = b.getBoundingClientRect(); b.style.transform = `translate(${(e.clientX - r.left - r.width/2) * .18}px,${(e.clientY - r.top - r.height/2) * .25}px)`; });
    b.addEventListener('pointerleave', () => b.style.transform = '');
  });

  // tilt product shot
  const stage = document.getElementById('stage');
  const preview = stage.querySelector('.win iframe');
  new ResizeObserver(() => preview.style.transform = `scale(${preview.parentElement.clientWidth/1600})`).observe(preview.parentElement);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  addEventListener('pointermove', e => { if (innerWidth < 760) return; const x = e.clientX / innerWidth - .5, y = e.clientY / innerHeight - .5; stage.style.transform = `rotateY(${x * 6}deg) rotateX(${-y * 4}deg)`; }, {passive:true});

  // draggable carousel
  const track = document.getElementById('track');
  let down = false, sx = 0, sl = 0;
  track.addEventListener('pointerdown', e => { down = true; sx = e.clientX; sl = track.scrollLeft; track.classList.add('drag'); track.setPointerCapture(e.pointerId); });
  track.addEventListener('pointermove', e => { if (down) track.scrollLeft = sl - (e.clientX - sx); });
  const up = () => { down = false; track.classList.remove('drag'); };
  track.addEventListener('pointerup', up); track.addEventListener('pointercancel', up);
  document.querySelectorAll('.arrows button').forEach(b => b.addEventListener('click', () => track.scrollBy({left: +b.dataset.d * 444, behavior:'smooth'})));

  // language switch
  const lines = [
    'Mera debit card <mark>kho gaya</mark> hai, <span class="en">please</span> usko <mark>block</mark> kar do, ending <mark>4521</mark>.',
    '<span class="hi">मेरा डेबिट कार्ड <mark>खो गया</mark> है, कृपया उसे <mark>ब्लॉक</mark> कर दीजिए, आख़िरी अंक <mark>4521</mark>।</span>',
    'I\'ve <mark>lost</mark> my debit card. Please <mark>block</mark> it, the one ending <mark>4521</mark>.'
  ];
  const say = document.getElementById('say'), bs = document.querySelectorAll('.switch button');
  let li = 0, timer;
  const show = i => { li = i; say.style.opacity = 0; setTimeout(() => { say.innerHTML = lines[i]; say.style.opacity = 1; }, 250); bs.forEach((b, j) => b.classList.toggle('on', j === i)); };
  bs.forEach(b => b.addEventListener('click', () => { clearInterval(timer); show(+b.dataset.l); }));
  show(0); if(!reduced) timer = setInterval(() => show((li + 1) % 3), 4200);
}
