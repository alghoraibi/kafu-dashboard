(function(){
"use strict";
var $=function(s){return document.querySelector(s)},D=JSON.parse($("#data").textContent),S={},ready=false;
var LOCAL=location.hostname==="127.0.0.1",CLOUD=!LOCAL&&!!(window.claude&&claude.use);
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function ls(k,v){try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){return null}}
function url(u){return /^https?:\/\//.test(u||"")?u:""}

/* dates: always Riyadh */
function today(){return new Date().toLocaleDateString("en-CA",{timeZone:"Asia/Riyadh"})}
function mins(){var t=new Date().toLocaleTimeString("en-GB",{timeZone:"Asia/Riyadh",hour:"2-digit",minute:"2-digit"}).split(":");return t[0]%24*60+ +t[1]}
function add(d,n){var x=new Date(d+"T12:00:00Z");x.setUTCDate(x.getUTCDate()+n);return x.toISOString().slice(0,10)}
function diff(d){return d?Math.round((Date.parse(d+"T12:00:00Z")-Date.parse(today()+"T12:00:00Z"))/864e5):null}
function wd(d){return new Date(d+"T12:00:00Z").getUTCDay()}
function sunday(d){return add(d,-wd(d))}
var DAY=["الأحد","الاثنين","الثلاثاء","الأربعاء","الخميس","الجمعة","السبت"],DS=["ح","ن","ث","ر","خ","ج","س"],MON=["يناير","فبراير","مارس","أبريل","مايو","يونيو","يوليو","أغسطس","سبتمبر","أكتوبر","نوفمبر","ديسمبر"];
function nice(d){return +d.slice(8)+" "+MON[d.slice(5,7)-1]}
function dn(n){return n===1?"يوم":n===2?"يومين":n<=10?n+" أيام":n+" يوم"}
function cnt(n,one,two,few,many){return n===1?one:n===2?two:n>2&&n<11?n+" "+few:n+" "+many}
function badge(d){var n=diff(d);if(n===null)return"";var r=n<0?["متأخر "+dn(-n),"hot"]:n===0?["اليوم","soon"]:n===1?["بكرة","soon"]:n<=7?["بعد "+dn(n),""]:[nice(d),""];return'<span class="tg '+r[1]+'">'+r[0]+"</span>"}
function h12(t){var a=t.split(":");return(a[0]%12||12)+":"+a[1]+" "+(a[0]<12?"ص":"م")}

/* storage: Claude page = private synced database, PC app = file on the PC, public site = this device */
var db=null,queue={},KEY="kafu_v3";
function status(t){document.querySelectorAll("[data-sync]").forEach(function(e){e.textContent=t})}
function flush(k){var q=queue[k];if(!q||q.on)return;q.on=true;q.again=false;var v=S[k]||{gone:1},p;
 if(db)p=db.doc("k/"+k).set(v);
 else if(LOCAL)p=fetch("/state",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({k:k,v:v})}).then(function(r){if(!r.ok)throw 0});
 else p=new Promise(function(ok,no){try{var c=saved();c[k]=v;localStorage.setItem(KEY,JSON.stringify(c));S=c;ok()}catch(e){no(e)}}); /* another tab may have saved since */
 p.then(function(){q.on=false;if(q.again)flush(k);else delete queue[k]},function(){delete queue[k];toast("ما انحفظ، جرب مرة ثانية")})}
function put(k,v,quiet){if(!ready){toast("لحظة، أحمل تسجيلك");return false}S[k]=v;if(queue[k])queue[k].again=true;else queue[k]={};flush(k);if(!quiet)render();return true}
/* An edit keeps the tracker's value it replaced (b). When the tracker changes that value later, the tracker wins. */
function base(k){var m=/^(task|app)_(.+)$/.exec(k);return m?D[m[1]+"s"].filter(function(x){return x.id===m[2]})[0]:null}
function over(k,x){var s=S[k]||{},b=s.b||{},r=Object.assign({k:k},x);Object.keys(s).forEach(function(f){if(f!=="b"&&!(f in b&&b[f]!==(x[f]==null?"":x[f])))r[f]=s[f]});return r}
function patch(k,o,quiet){var x=base(k),n=Object.assign({},S[k],o);if(x){n.b=Object.assign({},n.b);Object.keys(o).forEach(function(f){n.b[f]=x[f]==null?"":x[f]})}return put(k,n,quiet)}
function changed(x,o){var r={};Object.keys(o).forEach(function(f){if(o[f]!==(x[f]==null?"":x[f]))r[f]=o[f]});return r}
function change(k,o,msg){var old=S[k];if(patch(k,o))toast(msg,function(){put(k,old||(/^(capp|add)_/.test(k)?{gone:1}:{}))})}
function start(){ready=true;old();D.tasks.forEach(function(x){var a="task_"+x.old,k="task_"+x.id;if(S[a]&&!S[k])put(k,S[a],true)});render();ring()}
function old(){ /* ticks saved by the previous version of this page on this device */
 if(ls("kafu_v3_moved"))return;var map=["phone","dark","family","walk"],i,k,v;
 try{for(i=0;i<localStorage.length;i++){k=localStorage.key(i);if(!/^kafu_in_\d{4}-/.test(k))continue;v=JSON.parse(localStorage.getItem(k))||{};k="day_"+k.slice(8);if(S[k])continue;
  var h={};(v.c||[]).forEach(function(c){if(map[c])h[map[c]]=1});put(k,{h:h,w:v.w||0,m:v.m||0},true)}}catch(e){}ls("kafu_v3_moved","1")}
function load(){
 if(CLOUD){status("أوصل للمزامنة…");var slow=setTimeout(function(){status("المزامنة متأخرة، حدّث الصفحة لو طولت")},12000);
  claude.use("db").then(function(d){if(!d)throw 0;db=d;d.collection("k").onSnapshot(function(s){if(s.metadata&&s.metadata.fromCache&&!ready)return;
   clearTimeout(slow);var n={};s.docs.forEach(function(x){n[x.id]=Object.assign({},x.data())});Object.keys(queue).forEach(function(k){if(S[k])n[k]=S[k]});S=n;status("متزامن بين أجهزتك");if(!ready)start();else if(!typing())render()},
   function(){clearTimeout(slow);status("انقطعت المزامنة، حدّث الصفحة")})}).catch(function(){clearTimeout(slow);db=null;device()})}
 else if(LOCAL)fetch("/state").then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){S=j;status("محفوظ على الكمبيوتر");start()}).catch(function(){status("ما قدرت أفتح تسجيلك، أعد تشغيل كفو")});
 else device()}
function saved(){try{return JSON.parse(localStorage.getItem(KEY))||{}}catch(e){return{}}}
function device(){S=saved();status("محفوظ على هالجهاز بس");start();addEventListener("storage",function(e){if(e.key===KEY){S=saved();if(!typing())render()}})}
function typing(){var a=document.activeElement;return !!a&&/INPUT|TEXTAREA|SELECT/.test(a.tagName)||$("#dlg").open}
window.kafuBusy=function(){return typing()||Object.keys(queue).length>0};

/* model */
function keys(p){return Object.keys(S).filter(function(k){return k.indexOf(p)===0&&!S[k].gone})}
function tasks(){var t=today();return D.tasks.map(function(x){return over("task_"+x.id,x)}).concat(keys("add_").map(function(k){return Object.assign({k:k,mine:1,n:""},S[k])})).filter(function(x){return!x.gone}).sort(function(a,b){
  function r(x){return!x.due?3:x.due===t?0:x.due<t?1:2}return r(a)-r(b)||(b.hot?1:0)-(a.hot?1:0)||(a.due||"").localeCompare(b.due||"")||(a.tm||"99").localeCompare(b.tm||"99")})}
function open_(){return tasks().filter(function(x){return!x.done})}
var ST={applied:"قدّمت",review:"رد أو مراجعة",interview:"مقابلة",offer:"عرض",rejected:"رفض"};
function apps(){return D.apps.map(function(x){return over("app_"+x.id,x)}).concat(keys("capp_").map(function(k){return Object.assign({k:k,mine:1,st:"applied"},S[k])})).filter(function(x){return!x.gone}).sort(function(a,b){return(a.fu||"9").localeCompare(b.fu||"9")})}
function live(a){return a.st!=="rejected"&&a.st!=="offer"}
function late(){return apps().filter(function(a){return live(a)&&a.fu&&diff(a.fu)<=0})}
function jobs(){return D.jobs.map(function(x){return Object.assign({k:"job_"+x.id},x,S["job_"+x.id])})}
function habits(){var c=S.cfg_habits;return c&&c.list?c.list:D.habits}
function day(d){return S["day_"+d]||{}}
function has(d,h){return!!(day(d).h||{})[h]}
function week(){var s=sunday(today()),a=[];for(var i=0;i<7;i++)a.push(add(s,i));return a}
function hCount(h){return week().filter(function(d){return has(d,h)}).length}
function gDone(id){var s=S["grow_"+id];return s?s.d:D.growDone[id]}
function gNext(){return D.grow.filter(function(g){return!gDone(g.id)})[0]}

/* small parts */
var toastT;function toast(t,undo){var e=$("#toast");e.innerHTML="<span>"+esc(t)+"</span>"+(undo?"<button>تراجع</button>":"");if(undo)e.querySelector("button").onclick=function(){e.className="";undo()};e.className="on";clearTimeout(toastT);toastT=setTimeout(function(){e.className=""},undo?6000:2500)}
function btn(a,l,c,k){return'<button type="button" class="btn '+(c||"")+'" data-a="'+a+'"'+(k!=null?' data-k="'+esc(k)+'"':"")+">"+l+"</button>"}
function chip(a,k,l,on){return'<button type="button" class="chip" data-a="'+a+'" data-k="'+esc(k)+'" aria-pressed="'+!!on+'">'+l+"</button>"}
function taskRow(x){return'<li class="row'+(x.done?" done":"")+'"><button type="button" class="chk" data-a="done" data-k="'+esc(x.k)+'" aria-pressed="'+!!x.done+'" aria-label="خلصت: '+esc(x.t)+'"><i></i></button><button type="button" class="bd" data-a="task" data-k="'+esc(x.k)+'"><span class="tt">'+esc(x.t)+"</span>"+(x.n||x.tm?"<small>"+esc([x.tm?h12(x.tm):"",x.n].filter(Boolean).join(" · "))+"</small>":"")+"</button>"+(url(x.u)?'<a class="btn sm" href="'+esc(x.u)+'" target="_blank" rel="noopener">افتح</a>':"")+(x.done?"":badge(x.due))+"</li>"}
function html(id,h){var e=$(id);if(e.innerHTML!==h)e.innerHTML=h}

/* today */
var skip=0,timer=+ls("kafu_timer")||0;
function focusCard(){var L=open_().filter(function(x){return x.due&&diff(x.due)<=0}),g=gNext(),c;
 if(timer>Date.now()||timer&&Date.now()-timer<36e5){var r=Math.max(0,Math.ceil((timer-Date.now())/1000));
  return"<small>"+(r?"شغّال الحين، ركّز على هذي بس":"خلص الوقت. كفو")+'</small><p class="ft">'+esc(ls("kafu_timer_t")||"")+'</p><div class="acts"><span class="clock num" id="clock" role="timer">'+Math.floor(r/60)+":"+("0"+r%60).slice(-2)+"</span>"+btn("stop",r?"وقّف":"تمام","pri")+"</div>"}
 if(L.length){c=L[skip%L.length];return"<small>"+(skip%L.length?"التالي":"الأهم الحين")+" · "+(diff(c.due)<0?"متأخرة "+dn(-diff(c.due)):"اليوم"+(c.tm?" "+h12(c.tm):""))+'</small><p class="ft">'+esc(c.t)+'</p><div class="acts">'+btn("done","خلصتها","pri",c.k)+btn("go","ابدأ 15 دقيقة","",c.t)+btn("later","بكرة","",c.k)+(L.length>1?btn("skip","غيرها","link"):"")+"</div>"}
 if(g)return'<small>خطوتك الجاية في التطوير</small><p class="ft">'+esc(g.skill+": "+g.start)+'</p><div class="acts">'+(url(g.link)?'<a class="btn pri" target="_blank" rel="noopener" href="'+esc(g.link)+'">افتح الرابط</a>':"")+btn("go","ابدأ 15 دقيقة","",g.task)+btn("go5","5 دقايق بس","",g.mini)+"</div>";
 return'<small>اليوم</small><p class="ft">ما عليك شي مستعجل. استانس.</p>'}
function line(d,label){var p=D.plan.filter(function(x){return x[0]===d})[0];function at(t){var a=t.split(":");return(+a[0]*60+ +a[1])/14.4}
 function seg(a,b,c,l){return'<span class="seg '+c+'" style="inset-inline-start:'+a.toFixed(1)+"%;width:"+(b-a).toFixed(1)+'%">'+l+"</span>"}
 var s="",W={n:[0,480],m:[480,960],e:[960,1440]};
 if(p){if(W[p[1]])s+=seg(W[p[1]][0]/14.4,W[p[1]][1]/14.4,"work","دوام");s+=seg(at(p[2]),at(p[3]),"sleep","نوم "+h12(p[2]).replace(/ .$/,"")+"–"+h12(p[3]).replace(/ .$/,""))}
 open_().forEach(function(x){if(x.due===d&&x.tm)s+='<span class="dot" role="img" aria-label="'+esc(x.t+" "+h12(x.tm))+'" title="'+esc(x.t)+'" style="inset-inline-start:'+at(x.tm)+'%"></span>'});
 if(d===today())s+='<span class="nowm" style="inset-inline-start:'+(mins()/14.4).toFixed(1)+'%"></span>';
 return"<span>"+label+'</span><div class="track">'+s+"</div>"}
function dayCard(){var t=today(),m=add(t,1);if(!D.plan.some(function(p){return p[0]>=t}))return'<h2>يومك</h2><p class="empty">جدول الشفتات الجاي ما وصل. قل لكفو: حدّث لوحة نومي.</p>';
 var p=D.plan.filter(function(x){return x[0]===t})[0];
 return'<h2>يومك <small>الدوام والنوم المقترح</small></h2><div class="dl">'+line(t,"اليوم")+line(m,"بكرة")+'<span></span><div class="axis num"><span style="right:0">12 ص</span><span style="right:25%">6 ص</span><span style="right:50%">12 ظ</span><span style="right:75%">6 م</span><span style="right:100%">12 ص</span></div></div>'+(p&&p[4]?'<p class="mut">'+esc(p[4])+"</p>":"")}
function habBtn(h,d){return'<button type="button" class="hab" data-a="hab" data-k="'+esc(h.id)+'" aria-pressed="'+has(d,h.id)+'"><i></i><span>'+esc(h.t)+"</span></button>"}
function inputs(){var t=today(),x=day(t),H=habits(),n=H.filter(function(h){return has(t,h.id)}).length;
 return"<h2>إدخالاتك <small>"+n+" من "+H.length+'</small></h2><div class="habs">'+H.map(function(h){return habBtn(h,t)}).join("")+'</div><div class="inp"><div><span>موية (كوب)</span><button type="button" class="sq" data-a="water" data-k="-1" aria-label="نقص كوب">−</button><b class="num">'+(+x.w||0)+'</b><button type="button" class="sq" data-a="water" data-k="1" aria-label="زيد كوب">+</button></div><div><span>مزاجك (1 تعبان، 5 ممتاز)</span>'+[1,2,3,4,5].map(function(i){return'<button type="button" class="sq" data-a="mood" data-k="'+i+'" aria-pressed="'+(x.m===i)+'">'+i+"</button>"}).join("")+"</div></div>"}
function vToday(){html("#focus",focusCard());html("#day",dayCard());
 var L=open_().filter(function(x){return x.due&&diff(x.due)<=0}),N=open_().filter(function(x){return x.due&&diff(x.due)>0}).slice(0,3),l=late().length;
 html("#tlist",(L.length?L.slice(0,6).map(taskRow).join(""):'<li class="empty">خلصت مهام اليوم.</li>')+(L.length>6?'<li class="row">'+btn("view","باقي "+cnt(L.length-6,"مهمة وحدة","مهمتين","مهام","مهمة")+"، اعرض الكل","sm","tasks")+"</li>":"")+(L.length<4?N.map(taskRow).join(""):""));html("#tcount",L.length?cnt(L.length,"مهمة وحدة","مهمتين","مهام","مهمة"):"");
 var a=apps(),w=week()[0];html("#pulse",'<h2>البحث عن وظيفة</h2><div class="big"><div><b class="num">'+l+"</b><span>متابعات وصل وقتها</span></div><div><b class=\"num\">"+a.filter(function(x){return x.sent>=w}).length+'</b><span>تقديمات هالأسبوع</span></div><div><b class="num">'+a.filter(live).length+"</b><span>تنتظر رد</span></div></div>"+(l?'<ul style="margin-top:8px">'+late().slice(0,3).map(appRow).join("")+"</ul>":"")+'<p style="margin-top:10px">'+btn("view","كل التقديمات","sm","jobs")+"</p>");
 html("#inputs",inputs())}

/* tasks */
var area="all",AREA={job:"وظايف",study:"دراسة وتطوير",life:"شخصي"};
function vTasks(){var L=tasks(),O=L.filter(function(x){return!x.done&&(area==="all"||x.a===area)}),t=today(),e=add(t,6-wd(t));
 html("#tchips",chip("area","all","الكل",area==="all")+Object.keys(AREA).map(function(k){return chip("area",k,AREA[k],area===k)}).join(""));
 var G=[["متأخرة",function(x){return x.due&&x.due<t},"hot"],["اليوم",function(x){return x.due===t}],["باقي الأسبوع",function(x){return x.due>t&&x.due<=e}],["بعدين",function(x){return x.due>e}],["بدون موعد",function(x){return!x.due}]];
 html("#tall",(G.map(function(g){var r=O.filter(g[1]);return r.length?'<h3 class="gh '+(g[2]||"")+'">'+g[0]+" · "+r.length+"</h3><ul>"+r.map(taskRow).join("")+"</ul>":""}).join("")||'<p class="empty">ما فيه مهام هنا.</p>'));
 var d=L.filter(function(x){return x.done}).sort(function(a,b){return(b.dd||"").localeCompare(a.dd||"")});html("#tdone",d.length?"<h2>خلصتها <small>"+d.length+"</small></h2><ul>"+d.slice(0,15).map(taskRow).join("")+"</ul>":"")}

/* jobs */
var stage="applied",q="",city="",sort="m",more=12;
function appRow(a){var w=a.sent?-diff(a.sent):null;return'<li class="row"><button type="button" class="bd" data-a="app" data-k="'+esc(a.k)+'"><span class="tt en">'+esc(a.role||a.co)+"</span><small>"+(a.role?"<bdi>"+esc(a.co)+"</bdi>":"")+(w===null?"":(a.role?" · ":"")+(w<=0?"قدّمت اليوم":"من "+dn(w)))+(a.note?" · "+esc(a.note):"")+"</small></button>"+(live(a)&&a.fu&&diff(a.fu)<=0?btn("followed","تابعت","sm",a.k):"")+(live(a)?badge(a.fu):"")+"</li>"}
function jobRow(j){return'<li class="row"><span class="pct num">'+(j.m?j.m+"%":"—")+'</span><div class="bd"><span class="tt en">'+esc(j.t)+'</span><small class="en">'+esc([j.co,j.city].filter(Boolean).join(" · "))+"</small>"+(j.n?"<small>"+esc(j.n)+"</small>":"")+"</div>"+(url(j.u)?'<a class="btn sm" target="_blank" rel="noopener" href="'+esc(j.u)+'">افتح</a>':"")+(j.b==="new"?'<button type="button" class="sq" data-a="nojob" data-k="'+esc(j.k)+'" aria-label="تجاهل '+esc(j.t)+'">×</button>':"")+"</li>"}
function vJobs(){var A=apps(),J=jobs().filter(function(j){return!j.no}),R=J.filter(function(j){return j.b==="ready"}),l=late();
 function n(s){return A.filter(function(a){return a.st===s}).length}
 var re=A.length-n("applied");
 html("#pipe",[["ready","جاهز للإرسال",R.length]].concat(Object.keys(ST).map(function(s){return[s,ST[s],n(s)]})).map(function(x){return'<button type="button" data-a="stage" data-k="'+x[0]+'" aria-pressed="'+(stage===x[0])+'"><b class="num">'+x[2]+"</b>"+x[1]+"</button>"}).join(""));
 html("#rate",A.length?"جاك جواب من "+re+" من أصل "+A.length+" ("+Math.round(100*re/A.length)+"%)"+(l.length?" · متابعات وصل وقتها: "+l.length:""):"");
 html("#alist",stage==="ready"?R.map(jobRow).join("")||'<li class="empty">ما فيه طلب جاهز.</li>':A.filter(function(a){return a.st===stage}).map(appRow).join("")||'<li class="empty">ما فيه شي هنا للحين.</li>');
 var N=J.filter(function(j){return j.b==="new"}),C={};N.forEach(function(j){C[j.c]=1});
 html("#jcity",'<option value="">كل المدن</option>'+Object.keys(C).map(function(c){return"<option"+(c===city?" selected":"")+">"+esc(c)+"</option>"}).join(""));
 var F=N.filter(function(j){return(!city||j.c===city)&&(!q||(j.t+" "+j.co+" "+j.city).toLowerCase().indexOf(q)>=0)}).sort(function(a,b){return sort==="m"?b.m-a.m:b.d.localeCompare(a.d)});
 html("#jcount",F.length+" من "+N.length);html("#jlist",F.slice(0,more).map(jobRow).join("")||'<li class="empty">ما لقيت وظيفة بهالبحث.</li>');html("#jmore",F.length>more?btn("more","اعرض الباقي ("+(F.length-more)+")","sm"):"")}

/* week */
function vWeek(){var W=week(),t=today(),H=habits();
 html("#wgrid",'<table class="wk"><thead><tr><th></th>'+W.map(function(d){return'<th class="'+(d===t?"td":"")+'" scope="col"><span aria-label="'+DAY[wd(d)]+'">'+DS[wd(d)]+"</span></th>"}).join("")+"<th>الهدف</th></tr></thead><tbody>"+H.map(function(h){var n=hCount(h.id);return'<tr><th scope="row">'+esc(h.t)+"</th>"+W.map(function(d){return'<td><button type="button" class="cell" data-a="cell" data-k="'+esc(h.id)+'" data-d="'+d+'" aria-pressed="'+has(d,h.id)+'" aria-label="'+esc(h.t+" "+DAY[wd(d)])+'"'+(d>t?" disabled":"")+"></button></td>"}).join("")+'<td><span class="gl num '+(n>=h.g?"ok":"")+'">'+n+" / "+h.g+"</span></td></tr>"}).join("")+"</tbody></table>");
 var s=add(W[0],-28),c="",any=0;for(var i=0;i<35;i++){var d=add(s,i),v=H.length?H.filter(function(h){return has(d,h.id)}).length/H.length:0;if(v)any++;c+='<i class="'+(d===t?"now":"")+'" style="--v:'+(d>t?0:v).toFixed(2)+'" title="'+nice(d)+": "+Math.round(v*100)+'%"><span class="num">'+ +d.slice(8)+"</span></i>"}
 html("#heat",'<div class="heat">'+DS.map(function(x){return'<span class="mut" style="text-align:center">'+x+"</span>"}).join("")+c+'</div><p class="mut" style="margin-top:10px">'+(any?"كل ما غمق اليوم، سويت فيه عادات أكثر.":"يبدأ يتلون من أول عادة تعلمها.")+"</p>");
 var g=D.grow,dn_=g.filter(function(x){return gDone(x.id)}).length,nx=gNext();
 html("#grow","<h2>خطة التطوير <small>"+dn_+" من "+g.length+' جلسات</small></h2><div class="prog"><i style="width:'+(g.length?100*dn_/g.length:0)+'%"></i></div>'+(nx?'<p style="margin:12px 0"><b>'+esc(nx.id+" · "+nx.skill)+"</b><br>"+esc(nx.task)+'</p><div class="chips">'+(url(nx.link)?'<a class="btn sm" target="_blank" rel="noopener" href="'+esc(nx.link)+'">افتح الرابط</a>':"")+btn("gdone","خلصت الجلسة","sm pri",nx.id)+'</div><p class="mut">ما عندك خلق؟ '+esc(nx.mini)+" (5 دقايق)</p>":"<p>خلصت السبرنت كامل.</p>"));
 var td=tasks().filter(function(x){return x.done&&x.dd>=W[0]}).length,ap=apps().filter(function(a){return a.sent>=W[0]}).length,hit=H.filter(function(h){return hCount(h.id)>=h.g}).length;
 html("#rev",'<div class="big"><div><b class="num">'+td+'</b><span>مهام خلصتها</span></div><div><b class="num">'+ap+'</b><span>تقديمات</span></div><div><b class="num">'+hit+" / "+H.length+"</b><span>عادات وصلت هدفها</span></div></div>");
 var r=S["week_"+W[0]]||{};document.querySelectorAll("[data-rev]").forEach(function(e){if(e!==document.activeElement)e.value=r[e.dataset.rev]||""})}
function vHealth(){var t=today(),c="",any=0;for(var i=13;i>=0;i--){var d=add(t,-i),x=day(d);if(x.m||x.w)any++;c+='<tr><td>'+nice(d)+"</td><td>"+(x.m?x.m+" / 5":"—")+"</td><td>"+(x.w||"—")+"</td></tr>"}
 html("#hlog",any?'<table class="wk num"><thead><tr><th>اليوم</th><th>المزاج</th><th>الموية</th></tr></thead><tbody>'+c+"</tbody></table>":'<p class="empty">علّم مزاجك ومويتك من صفحة اليوم، ويطلع سجلهم هنا.</p>')}

/* render + nav */
var view="today";
function render(){vToday();vTasks();vJobs();vWeek();vHealth();var n=open_().filter(function(x){return x.due&&diff(x.due)<=0}).length,l=late().length;
 $("#nT").textContent=n||"";$("#nT").hidden=!n;$("#nJ").textContent=l||"";$("#nJ").hidden=!l}
function go(v,keep){if(!$('[data-view="'+v+'"]'))v="today";view=v;try{sessionStorage.setItem("kafu_view",v)}catch(e){}document.querySelectorAll("[data-view]").forEach(function(e){e.hidden=e.dataset.view!==v});document.querySelectorAll(".nav [data-k]").forEach(function(b){if(b.dataset.k===v)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});if(!keep)scrollTo(0,0)}
function paint(){var n=new Date(),h=Math.floor(mins()/60),k=h>=5&&h<12?"morning":h>=12&&h<17?"noon":h>=17&&h<21?"evening":"night";document.body.dataset.t=k;
 $("#hi").textContent={morning:"صباح الخير يا أحمد",noon:"هلا أحمد",evening:"مساء الخير يا أحمد",night:"مساء النور يا أحمد"}[k];
 try{$("#date").textContent=n.toLocaleDateString("ar-SA-u-ca-gregory-nu-latn",{weekday:"long",day:"numeric",month:"long",timeZone:"Asia/Riyadh"})+" · "+n.toLocaleDateString("ar-SA-u-ca-islamic-umalqura-nu-latn",{day:"numeric",month:"long",timeZone:"Asia/Riyadh"})}catch(e){}}

/* dialogs */
var dlg=$("#dlg"),onSave=null;
function ask(title,body,save,del){dlg.innerHTML='<form method="dialog"><h2>'+title+"</h2>"+body+'<div class="acts"><button class="btn pri" value="ok">حفظ</button><button class="btn" value="no" formnovalidate>إلغاء</button>'+(del?'<button class="btn del" value="del" formnovalidate>حذف</button>':"")+"</div></form>";onSave=function(v){var f=dlg.querySelector("form");if(v==="ok")save(f);if(v==="del")del()};dlg.returnValue="";dlg.showModal()}
dlg.addEventListener("close",function(){var f=onSave;onSave=null;if(f)f(dlg.returnValue);dlg.returnValue=""});
function inp(l,n,v,x){return'<label class="lab">'+l+'<input name="'+n+'" value="'+esc(v)+'" '+(x||"")+"></label>"}
function sel(l,n,v,o){return'<label class="lab">'+l+'<select name="'+n+'">'+Object.keys(o).map(function(k){return'<option value="'+k+'"'+(k===v?" selected":"")+">"+o[k]+"</option>"}).join("")+"</select></label>"}
function taskDlg(k){var x=tasks().filter(function(i){return i.k===k})[0];if(!x)return;ask("المهمة",inp("وش المهمة","t",x.t,"required")+inp("الموعد","due",x.due||"",'type="date"')+sel("القسم","a",x.a||"life",AREA)+inp("ملاحظة","n",x.n||""),function(f){change(k,changed(x,{t:f.t.value.trim()||x.t,due:f.due.value,a:f.a.value,n:f.n.value.trim()}),"انحفظت")},function(){change(k,{gone:1},"انحذفت من اللوحة")})}
function appDlg(k){var x=k?apps().filter(function(i){return i.k===k})[0]:{st:"applied",sent:today(),fu:add(today(),7)};if(!x)return;
 ask(k?"التقديم":"تقديم جديد",inp("الشركة","co",x.co||"","required")+inp("الوظيفة","role",x.role||"")+sel("المرحلة","st",x.st,ST)+inp("تاريخ التقديم","sent",x.sent||"",'type="date"')+inp("المتابعة الجاية","fu",x.fu||"",'type="date"')+inp("ملاحظة","note",x.note||""),
 function(f){var o={co:f.co.value.trim(),role:f.role.value.trim(),st:f.st.value,sent:f.sent.value,fu:f.fu.value,note:f.note.value.trim()};change(k||"capp_"+Date.now().toString(36),k?changed(x,o):o,"انحفظ")},k?function(){change(k,{gone:1},"انحذف من اللوحة")}:null)}
function habRow(h){return'<div class="hrow"><input data-id="'+esc(h.id)+'" value="'+esc(h.t)+'" aria-label="العادة"><input type="number" min="1" max="7" value="'+h.g+'" aria-label="كم يوم بالأسبوع"><button type="button" class="sq" data-a="hdel" aria-label="شيل">×</button></div>'}
function habDlg(){ask("عاداتك",'<p class="mut">العادة، وكم يوم بالأسبوع تكفيك.</p><div id="hrows">'+habits().map(habRow).join("")+'</div><p style="margin-top:10px">'+btn("hadd","+ عادة","sm")+"</p>",function(f){var L=[];f.querySelectorAll(".hrow").forEach(function(r){var i=r.querySelectorAll("input"),t=i[0].value.trim();if(t)L.push({id:i[0].dataset.id,t:t,g:Math.max(1,Math.min(7,+i[1].value||5))})});change("cfg_habits",{list:L},"انحفظت عاداتك")})}

/* actions */
function setHab(d,h){var x=Object.assign({},day(d).h);if(x[h])delete x[h];else x[h]=1;patch("day_"+d,{h:x})}
var ACT={view:function(k){go(k)},skip:function(){skip++;vToday()},
 done:function(k){var x=tasks().filter(function(i){return i.k===k})[0];if(x&&x.done)patch(k,{done:0,dd:""});else{skip=0;change(k,{done:1,dd:today()},"كفو، خلصتها")}},
 later:function(k){change(k,{due:add(today(),1)},"تأجلت لبكرة")},go:function(t){run(15,t)},go5:function(t){run(5,t)},stop:function(){timer=0;ls("kafu_timer","0");vToday()},
 task:taskDlg,app:appDlg,newapp:function(){appDlg()},habits:habDlg,area:function(k){area=k;vTasks()},stage:function(k){stage=k;vJobs()},more:function(){more+=20;vJobs()},
 followed:function(k){change(k,{fu:add(today(),7)},"المتابعة الجاية بعد أسبوع")},nojob:function(k){change(k,{no:1},"ما عاد تطلع لك")},
 hab:function(k){setHab(today(),k)},cell:function(k,b){setHab(b.dataset.d,k)},water:function(k){var t=today();patch("day_"+t,{w:Math.max(0,Math.min(30,(+day(t).w||0)+ +k))})},mood:function(k){var t=today();patch("day_"+t,{m:day(t).m===+k?0:+k})},
 gdone:function(k){var t=today(),old=S["grow_"+k];if(!patch("grow_"+k,{d:t}))return;var ticked=!has(t,"dev");if(ticked)setHab(t,"dev");toast("كفو، جلسة خلصت",function(){put("grow_"+k,old||{});if(ticked&&has(t,"dev"))setHab(t,"dev")})},
 hadd:function(){$("#hrows").insertAdjacentHTML("beforeend",habRow({id:"h"+Date.now().toString(36),t:"",g:3}))},hdel:function(k,b){b.parentNode.remove()}};
/* The phone sleeps through the last second, so ring once whenever the time has passed. */
function ring(){if(!timer)return;var r=Math.ceil((timer-Date.now())/1000),c=$("#clock");if(r>0){if(c)c.textContent=Math.floor(r/60)+":"+("0"+r%60).slice(-2)}else if(r>-3600&&ls("kafu_rung")!==String(timer)){ls("kafu_rung",String(timer));vToday();toast("خلص الوقت. كفو")}}
function run(m,t){timer=Date.now()+m*6e4;ls("kafu_timer",String(timer));ls("kafu_timer_t",t);vToday();scrollTo(0,0)}
document.addEventListener("click",function(e){var b=e.target.closest("[data-a]");if(b&&ACT[b.dataset.a])ACT[b.dataset.a](b.dataset.k,b)});
document.querySelectorAll(".quick").forEach(function(f){f.addEventListener("submit",function(e){e.preventDefault();var i=f.querySelector("input"),t=i.value.trim(),d="";if(!t)return;
 var m=t.match(/(?:^|\s)(اليوم|بكرة|بكره)$/);if(m){d=m[1]==="اليوم"?today():add(today(),1);t=t.slice(0,m.index).trim()||t}else if(f.dataset.due)d=today();
 if(put("add_"+Date.now().toString(36),{t:t,due:d,a:area==="all"?"life":area})){i.value="";toast("انضافت"+(d?"":" بدون موعد"))}})});
$("#jq").addEventListener("input",function(){q=this.value.trim().toLowerCase();more=12;vJobs()});$("#jcity").addEventListener("change",function(){city=this.value;vJobs()});$("#jsort").addEventListener("change",function(){sort=this.value;vJobs()});
var rt;function saveRev(){clearTimeout(rt);rt=null;var o={};document.querySelectorAll("[data-rev]").forEach(function(x){o[x.dataset.rev]=x.value});patch("week_"+week()[0],o,true)}
document.querySelectorAll("[data-rev]").forEach(function(e){e.addEventListener("input",function(){clearTimeout(rt);rt=setTimeout(saveRev,700)});e.addEventListener("blur",function(){if(rt)saveRev()})});

/* chart tips (health page) */
var T=document.createElement("div");T.id="tip";document.body.appendChild(T);function hide(){T.style.display="none"}
function tip(e){var b=e.target.closest&&e.target.closest("[data-tip]");if(!b)return hide();T.textContent=b.dataset.tip;T.style.display="block";var r=b.getBoundingClientRect(),i=b.querySelector("i").getBoundingClientRect(),w=T.offsetWidth;T.style.left=Math.max(8,Math.min(innerWidth-w-8,r.left+r.width/2-w/2))+"px";T.style.top=Math.max(8,i.top-T.offsetHeight-8)+"px"}
document.addEventListener("pointerover",tip);document.addEventListener("focusin",tip);addEventListener("scroll",hide,{passive:true});

try{view=sessionStorage.getItem("kafu_view")||"today"}catch(e){}
paint();render();go(view,true);load();
setInterval(function(){paint();if(!typing())render()},60000);
setInterval(ring,1000);
document.addEventListener("visibilitychange",function(){if(!document.hidden){paint();if(!typing())render();ring()}});
if(LOCAL)setInterval(function(){if(!document.hidden&&!window.kafuBusy())location.reload()},300000);
})();
