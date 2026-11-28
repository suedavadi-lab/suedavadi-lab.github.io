'use strict';
// 1. Language switching (all content stays in the HTML file).
const buttons = document.querySelectorAll('[data-lang]');
function setLanguage(lang) {
  document.documentElement.lang = lang;
  document.querySelectorAll('[data-en][data-tr]').forEach(element => {
    element.textContent = element.dataset[lang];
  });
  buttons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.lang === lang)));
  document.title = lang === 'tr' ? 'Sueda Vadi — Dijital Keşif Alanı' : 'Sueda Vadi — Digital Playground';
  document.getElementById('graph').setAttribute('aria-label', lang === 'tr' ? 'İkinci dereceden fonksiyon grafiği' : 'Graph of a quadratic function');
  try { localStorage.setItem('playground-language', lang); } catch (_) { /* storage may be disabled */ }
}
buttons.forEach(button => button.addEventListener('click', () => setLanguage(button.dataset.lang)));
let language = 'en';
try { if (localStorage.getItem('playground-language') === 'tr') language = 'tr'; } catch (_) {}
setLanguage(language);
// 2. Interactive quadratic graph: f(x) = ax², x in [-4,4], y in [-8,8].
const ns = 'http://www.w3.org/2000/svg';
const grid = document.getElementById('grid-lines');
const xPixel = x => 210 + x * 45.5;
const yPixel = y => 130 - y * 14.25;
function svgElement(tag, attributes, text) {
  const el = document.createElementNS(ns, tag);
  Object.entries(attributes).forEach(([key,value]) => el.setAttribute(key, value));
  if (text !== undefined) el.textContent = text;
  grid.appendChild(el);
}
for (let x=-4;x<=4;x++) {
  svgElement('line',{x1:xPixel(x),x2:xPixel(x),y1:16,y2:244,stroke:x===0?'#92b5ae':'#36525a','stroke-width':x===0?1.4:.7});
  if (x!==0 && x%2===0) svgElement('text',{x:xPixel(x),y:144,'text-anchor':'middle',fill:'#b4c8c7','font-size':10},x);
}
for (let y=-8;y<=8;y+=2) {
  svgElement('line',{x1:28,x2:392,y1:yPixel(y),y2:yPixel(y),stroke:y===0?'#92b5ae':'#36525a','stroke-width':y===0?1.4:.7});
  if (y!==0 && y%4===0) svgElement('text',{x:201,y:yPixel(y)+4,'text-anchor':'end',fill:'#b4c8c7','font-size':10},y);
}
const slider = document.getElementById('coefficient');
function draw() {
  const a = Number(slider.value);
  document.getElementById('a-value').textContent = a.toFixed(1);
  document.getElementById('equation').textContent = `f(x) = ${a.toFixed(1)}x²`;
  const points = Array.from({length:321},(_,i)=>{const x=-4+i/40;return `${i===0?'M':'L'}${xPixel(x).toFixed(2)} ${yPixel(a*x*x).toFixed(2)}`;});
  document.getElementById('curve').setAttribute('d',points.join(' '));
}
slider.addEventListener('input',draw);
document.getElementById('reset').addEventListener('click',()=>{slider.value='1';draw();});
draw();
document.getElementById('year').textContent = new Date().getFullYear();
