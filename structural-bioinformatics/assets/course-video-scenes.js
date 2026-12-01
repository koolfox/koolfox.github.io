// All coordinates and trajectories below are schematic teaching examples.
const lessons = [
  ['chain','از توالی تا شکل','زنجیره‌ای با همان ترتیب، در فضا خم می‌شود.'],
  ['join','مونومر و پلیمر','واحدهای جدا به یک زنجیره متصل می‌شوند.'],
  ['join','پیوند پپتیدی','اتصال میان دو باقی‌مانده در امتداد ستون فقرات شکل می‌گیرد.'],
  ['fold','دو ناحیهٔ ساختاری','بخش‌های یک زنجیره می‌توانند آرایش‌های موضعی متفاوت داشته باشند.'],
  ['pairs','جفت‌شدن بازها','در DNA دو رشتهٔ پادموازی از طریق بازهای مکمل جفت می‌شوند.'],
  ['select','انتخاب اتم','اتم‌های انتخاب‌شده روشن می‌شوند و بقیه زمینهٔ ساختاری را نشان می‌دهند.'],
  ['repeat','تکرار انتخاب','یک دستور انتخاب یکسان روی دو قاب اجرا می‌شود.'],
  ['align','تطابق صلب','با حذف انتقال، نقاط متناظر این دو شکل بر هم می‌افتند.'],
  ['radius','فاصله از مرکز','با باز شدن زنجیره، فاصلهٔ نقاط هم‌جرم از مرکز بیشتر می‌شود.'],
  ['sequence','نگاشت توالی','بخش مشترک دو رکورد توالی را با هم مقایسه کنید.'],
  ['density','برازش مدل','مرکزهای اتمی مدل به ناحیه‌های چگالی نزدیک می‌شوند.'],
  ['assembly','مجموعهٔ زیستی','واحد دوم با تبدیل هندسی در کنار واحد نخست قرار می‌گیرد.'],
  ['ligand','ثبت ورودی','حالت پروتون‌گیری می‌تواند برای همان اسکلت مولکولی تغییر کند.'],
  ['wells','چاه‌های انرژی','دو کمینه با یک سد از هم جدا شده‌اند.'],
  ['chain','تاخوردن زنجیره','فشرده‌شدن یک آرایش ممکن از زنجیره را ببینید.'],
  ['descent','کمینه‌سازی','حرکت در جهت کاهش انرژی به یک کمینهٔ محلی می‌رسد.'],
  ['ensemble','مجموعهٔ آرایش‌ها','یک زنجیره می‌تواند چندین آرایش متفاوت اختیار کند.'],
  ['mutation','تغییر تماس','با جابه‌جایی گروه جانبی، فاصله تا شریک تغییر می‌کند.'],
  ['spring','کشش پیوند','انحراف طول پیوند از مقدار تعادلی هزینهٔ انرژی دارد.'],
  ['steps','گام زمانی','فاصلهٔ نقاط روی مسیر نشان می‌دهد با چه گامی وضعیت ثبت می‌شود.'],
  ['sample','نمونه‌برداری','نقاط روی مسیر، قاب‌های متوالی یک حرکت نمونه‌اند.'],
  ['replicas','تکرارهای مستقل','مسیرهایی با آغاز نزدیک می‌توانند ناحیه‌های متفاوتی را بپیمایند.'],
  ['alignseq','نگاشت به الگو','شکاف در هم‌ترازی، نگاشت باقی‌مانده به الگو را تغییر می‌دهد.'],
  ['thread','نشاندن توالی','باقی‌مانده‌ها به‌ترتیب روی جایگاه‌های یک اسکلت ثابت می‌نشینند.'],
  ['confidence','اعتماد موضعی','در این مثال بخش انتهایی مدل با عدم‌قطعیت بیشتری نمایش داده شده است.'],
  ['dock','جایگاه اتصال','یک لیگاند چند وضعیت هندسی نزدیک حفره را می‌آزماید.'],
  ['redock','مقایسه با مرجع','وضعیت بازسازی‌شده را با جایگاه مرجع لیگاند مقایسه کنید.'],
  ['partners','انعطاف سطح تماس','هنگام نزدیک شدن دو شریک، شکل موضعی سطح نیز تغییر می‌کند.'],
  ['network','شبکهٔ تماس','فقط جفت‌های نزدیک‌تر از آستانه با یال متصل می‌شوند.'],
  ['weights','وزن یال','ضخامت یال‌ها اندازهٔ وزن فرضی ارتباط را نشان می‌دهد.']
];

export function drawExample(c, topic, p) {
  const [mode, title, explanation] = lessons[topic - 1];
  const blue = '#65baff', gold = '#ffc768', mint = '#69e1bc';
  const q = (1 - Math.cos(Math.PI * p)) / 2;
  function line(points, color = blue, width = 4) {
    c.strokeStyle = color; c.lineWidth = width; c.beginPath();
    points.forEach(([x,y], i) => i ? c.lineTo(x,y) : c.moveTo(x,y)); c.stroke();
  }
  function dot(x,y,r=9,color=mint) {
    c.fillStyle=color; c.beginPath(); c.arc(x,y,r,0,2*Math.PI); c.fill();
  }
  function label(s,x,y,color='white') {
    c.fillStyle=color; c.font='bold 21px sans-serif'; c.textAlign='center'; c.fillText(s,x,y);
  }
  function beads(points,color) { line(points,color); points.forEach(([x,y])=>dot(x,y,9,color)); }
  const points = Array.from({length:8},(_,i)=>[100+i*72,100+43*Math.sin(i*1.3)]);

  if (['sequence','pairs','alignseq'].includes(mode)) {
    const dna=mode==='pairs', a=dna?'ATGCGA':'MVKAGS', b=dna?'TACGCT':mode==='alignseq'?'MV-AGS':'MVKATS';
    for(let i=0;i<a.length;i++) {
      const x=160+i*72, y=150-22*q;
      if(i<=q*6 && b[i]!=='-') line([[x,78],[x,y-26]],a[i]===b[i]||dna?mint:gold);
      label(a[i],x,68); label(b[i],x,y);
    }
    if(dna){label('5′',95,68);label('3′',95,140);}
  } else if (['wells','descent','steps','sample','replicas'].includes(mode)) {
    const energy=['wells','descent'].includes(mode);
    const path = t => energy ? 102-52*Math.cos(t*4*Math.PI) : 102+52*Math.cos(t*3*Math.PI);
    line(Array.from({length:101},(_,i)=>[90+5.4*i,path(i/100)]));
    const t=mode==='descent' ? .52+.23*q : q;
    if(mode==='steps'||mode==='sample') for(let i=0;i<=Math.floor(q*12);i++)dot(90+45*i,path(i/12),6,gold);
    if(mode==='replicas')line(Array.from({length:51},(_,i)=>[90+540*q*i/50,path(q*i/50)+40*Math.sin(4*q*i/50)]),gold);
    dot(90+540*t,path(t),12);
    label(energy?'E':'y',58,52);label(energy?'q':'t',660,152);
  } else if (['dock','redock','partners','assembly','mutation'].includes(mode)) {
    const pocket=[[240,38],[330,55],[299,96],[335,140],[239,159]];
    beads(pocket,blue);
    const shape=(x,flex)=>[[x,78],[x-26,98],[x+flex,123],[x+52,110]];
    if(mode==='redock')beads(shape(345,0),'#809098');
    beads(shape(536-182*q,mode==='partners'?25*q:0),gold);
    if(mode==='mutation')line([[299,96],[510-182*q,98]],mint,2);
  } else if (['network','weights'].includes(mode)) {
    const nodes=[[200,55],[285,112],[380,50],[455,125],[555,75]];
    nodes.forEach(([x,y],i)=>nodes.slice(i+1).forEach(([a,b],j)=>{
      if(Math.hypot(a-x,b-y)<95+100*q)line([[x,y],[a,b]],blue,mode==='weights'?2+((i+j)%3)*4:3);
    }));nodes.forEach(([x,y])=>dot(x,y,13));
  } else if(mode==='spring'||mode==='ligand') {
    const x=365+85*q;
    line([[180,120],[255,74],[x,105],[x+57,60]]);
    dot(x,105,16,gold);
    if(mode==='ligand' && q>.45){line([[x,105],[x+38,144]],mint);label('H',x+49,158);}
    if(mode==='spring')label('r', (255+x)/2,62);
  } else {
    const moved=points.map(([x,y],i)=>{
      if(mode==='align'||mode==='density')return [x+45*(1-q),y+32*(1-q)];
      if(mode==='radius')return [350+(x-350)*(.55+.45*q),100+(y-100)*(.55+.45*q)];
      if(mode==='chain'||mode==='fold')return [x+(350-x)*.45*q,100+(y-100)*q*(mode==='fold'&&i<4?.4:1)];
      if(mode==='ensemble'||(mode==='confidence'&&i>4))return [x,y+28*Math.sin(i+2*Math.PI*p)];
      return [x,y];
    });
    if(mode==='density')points.forEach(([x,y])=>dot(x,y,23,'#315773'));
    if(mode==='align')beads(points,gold);
    if(mode==='radius')moved.forEach(pt=>line([[352,102],pt],gold,1));
    if(mode!=='join')line(moved);
    moved.forEach(([x,y],i)=>{
      const active=i<=q*8;
      if(mode==='join'&&i&&active)line([moved[i-1],[x,y]]);
      dot(x,y,mode==='confidence'&&i>4?17:10,
        ['repeat','select'].includes(mode)?(i%2===0&&q>.25?gold:blue):mint);
      if(mode==='thread'&&active)label('MVKAGSLT'[i],x,y-20);
    });
    if(mode==='repeat')label(p<.5?'frame 1':'frame 2',360,178);
  }
  return {title, explanation};
}
