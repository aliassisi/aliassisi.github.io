/* Meeting request: one or two time slots, written in the email with the visitor's time zone.
   Without this script the email opens with those lines empty to fill in. */
(function(){
  var d=document.querySelector('.ali-course .meeting');if(!d)return;
  var a=d.querySelector('a'),base=a.getAttribute('href'),box=[].slice.call(d.querySelectorAll('[type=checkbox]')),
      other=box[box.length-1],text=d.querySelector('[type=text]'),err=d.querySelector('.meeting-err');
  try{
    var z=Intl.DateTimeFormat().resolvedOptions().timeZone,m=-new Date().getTimezoneOffset(),h=Math.abs(m);
    if(z)base=base.replace('Time%20zone%20%28city%20or%20country%29%3A%20',function(){return 'Time%20zone%3A%20'+
      encodeURIComponent(z.replace(/_/g,' ')+' (GMT'+(m<0?'-':'+')+Math.floor(h/60)+(h%60?':'+('0'+h%60).slice(-2):'')+')');});
  }catch(e){}
  function update(){
    var on=box.filter(function(b){return b.checked;});
    box.forEach(function(b){b.disabled=on.length>1&&!b.checked;});
    text.disabled=other.disabled;
    var v=on.map(function(b){return b===other?'Other: '+text.value.trim():b.value;}).join('; ');
    a.href=base.replace('%28Italy%20time%29%3A%20',function(x){return x+encodeURIComponent(v);});
    if(on.length)err.hidden=true;
    return on.length;
  }
  box.forEach(function(b){b.addEventListener('change',update);});
  text.addEventListener('input',function(){other.checked=!!text.value.trim();update();});
  a.addEventListener('click',function(e){if(!update()){e.preventDefault();err.hidden=false;}});
  update();
})();
