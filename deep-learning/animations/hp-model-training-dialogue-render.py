import base64, hashlib, html, json, os, re, subprocess, sys, zipfile
from pathlib import Path

def run(*args): subprocess.run(args, check=True)
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    run(sys.executable, '-m', 'pip', 'install', '-q', 'playwright')
    from playwright.sync_api import sync_playwright
run(sys.executable, '-m', 'playwright', 'install-deps', 'chromium')
run(sys.executable, '-m', 'playwright', 'install', 'chromium')
root=next(Path('/kaggle/input').rglob('dialogue.json')).parent
out=Path('/kaggle/working'); stage=out/'stage'; stage.mkdir(exist_ok=True)
archives=list(root.rglob('audio.zip'))
if archives:
    with zipfile.ZipFile(archives[0]) as z: z.extractall(stage)
audio=next((stage if archives else root).rglob('001.wav')).parent
data=json.loads((root/'dialogue.json').read_text()); code=(root/'code.py').read_text().splitlines()
font=base64.b64encode((root/'font.woff2').read_bytes()).decode(); logo=base64.b64encode((root/'logo.png').read_bytes()).decode()
def dur(p): return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',str(p)]))
def timestamp(t):
    ms=round(t*1000); h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000); return f'{h:02}:{m:02}:{s:02}.{ms:03}'
turns=data['turns']; durations=[dur(audio/f'{i:03}.wav') for i in range(1,len(turns)+1)]; total=sum(durations)
assert len(turns)==11 and total>90
styles='''@font-face{font-family:v;src:url(data:font/woff2;base64,FONT)}*{box-sizing:border-box}body{margin:0;background:white;color:#16283f;font-family:v,Arial;direction:rtl}header{height:74px;border-bottom:2px solid #284e7a;display:flex;align-items:center;padding:8px 45px;gap:16px}header img{height:55px;width:55px;object-fit:contain;filter:brightness(0)}header h1{font-size:23px;margin:0}header span{margin-right:auto;font-size:17px}main{display:grid;grid-template-columns:690px 1fr;gap:20px;direction:ltr;padding:18px 35px 0;height:420px}.code{direction:ltr;background:#f5f7fa;border:1px solid #bdcad9;padding:15px 10px;font:14px/1.5 monospace;overflow:hidden}.ln{display:flex;white-space:pre-wrap;overflow-wrap:anywhere}.num{display:inline-block;color:#66788d;width:35px;flex-shrink:0;text-align:right;margin-right:12px}.active{background:#dbe8f7;border-left:4px solid #285e9d;padding-left:4px}.panel{direction:rtl;border-top:5px solid #285e9d;padding:15px 8px;text-align:center}.panel h2{font-size:24px;margin:8px 0 20px}.flow{display:flex;justify-content:center;align-items:center;gap:8px;direction:ltr;flex-wrap:wrap}.box{border:2px solid #285e9d;background:#edf3fa;padding:12px;color:#183c67;font-size:19px}.arrow{font-size:23px;color:#285e9d}.stats{display:flex;justify-content:center;gap:18px;direction:ltr;margin-top:22px;font:22px monospace}.stats b{display:block;padding:14px;border:2px solid #285e9d}.subtitle{position:absolute;bottom:57px;left:40px;right:40px;min-height:145px;border-top:1px solid #cbd5df;padding:12px 6px;text-align:right;font-size:23px;line-height:1.65}.subtitle strong{color:#285e9d}footer{position:absolute;bottom:0;left:40px;right:40px;height:48px;border-top:1px solid #cbd5df;display:flex;justify-content:space-between;align-items:center;color:#4b5e72;font-size:15px}'''.replace('FONT',font)
def diagram(i):
 if i in (4,5): return '<div class="flow"><span class="box">24 × 1</span><span class="arrow">→</span><span class="box">32 units</span><span class="arrow">→</span><span class="box">Dense(1)</span></div>'
 if i in (6,7): return '<div class="stats"><b>LSTM<br>4,385</b><b>GRU<br>3,393</b></div><p>پارامترهای قابل آموزش</p>'
 if i in (8,9): return '<div class="flow"><span class="box">Adam</span><span class="box">MSE</span><span class="box">batch 64</span></div><p>توقف زودهنگام: صبر ۵ دوره</p>'
 if i in (10,11): return '<div class="flow"><span class="box">۵ بذر</span><span class="box">حداکثر ۱۰۰ دوره</span><span class="box">صبر ۱۰</span></div><p>اجرای اول: ۴۰ دوره</p>'
 return '<div class="flow"><span class="box">LSTM</span><span class="arrow">↘</span><span class="box">make_model</span><span class="arrow">↗</span><span class="box">GRU</span></div>'
frames=[]; captions=['WEBVTT','']; end=0
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox']); page=b.new_page(viewport={'width':1280,'height':720},device_scale_factor=1)
 for i,(turn,seconds) in enumerate(zip(turns,durations),1):
  targets=turn.get('code_lines',[]); matches=[j for j,line in enumerate(code) if any(target.strip() in line.strip() or line.strip() in target.strip() for target in targets if line.strip())]
  center=matches[0] if matches else (5 if i==7 else 15); start=max(0,min(len(code)-9,center-3)); visible=code[start:start+9]
  lines=''.join('<div class="ln '+('active' if start+j in matches else '')+'"><span class="num">'+str(start+j+1)+'</span><span>'+html.escape(s)+'</span></div>' for j,s in enumerate(visible))
  titles=['تابع ساخت مدل','یک قالب برای دو مدل','تنظیمات مشترک','لایه های مدل','مسیر ورودی تا خروجی','تعداد پارامترها','مقایسه پارامترها','آموزش مدل','تنظیمات آموزش','توقف زودهنگام','اجرای اول و تکرار آزمایش']; title=titles[i-1]; label=html.escape(turn['speaker']); text=re.sub(r'([A-Za-z_][A-Za-z0-9_]*(?:\([0-9]+\))?)', r'<bdi dir="ltr">\1</bdi>', html.escape(turn['text_fa']))
  for beat in range(2):
   markup=f'''<!doctype html><html lang="fa" dir="rtl"><style>{styles}</style><header><img src="data:image/png;base64,{logo}"><h1>ساخت و آموزش دو مدل</h1><span>استاد: دکتر نگار مجمع</span></header><main><div class="code">{lines}</div><div class="panel"><h2>{title}</h2>{diagram(i) if beat else ''}</div></main><div class="subtitle"><strong>{label}:</strong> {text}</div><footer><span>پیش بینی توان برق خانه</span><span>ارایه دهنده: حسام شینی</span></footer></html>'''
   page.set_content(markup,wait_until='load');page.evaluate('document.fonts.ready');image=stage/f'{i:03}-{beat}.png';page.screenshot(path=str(image));frames.append((image,seconds/2))
  captions += [timestamp(end)+' --> '+timestamp(end+seconds),label+': '+turn['text_fa'],''];end+=seconds
 b.close()
(out/'hp-model-training-dialogue.fa.vtt').write_text('\n'.join(captions))
(stage/'frames.txt').write_text(''.join(f"file '{f}'\nduration {d:.6f}\n" for f,d in frames)+f"file '{frames[-1][0]}'\n")
(stage/'audio.txt').write_text(''.join(f"file '{audio/f'{i:03}.wav'}'\n" for i in range(1,len(turns)+1)))
run('ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(stage/'audio.txt'),'-c:a','pcm_s16le',str(stage/'all.wav'))
video=out/'hp-model-training-dialogue.mp4'
run('ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(stage/'frames.txt'),'-i',str(stage/'all.wav'),'-c:v','libx264','-preset','veryfast','-crf','25','-pix_fmt','yuv420p','-r','12','-c:a','aac','-b:a','96k','-movflags','+faststart','-t',str(total),str(video))
record={'id':data['id'],'source':data['source'],'duration_seconds':dur(video),'narration_duration_seconds':total,'turn_durations':durations,'voice_provider':'Google AI Studio Gemini 2.5 Flash Preview TTS','voices':{'teacher':'Zephyr','student':'Puck'},'sha256':hashlib.sha256(video.read_bytes()).hexdigest(),'caption_alignment':'measured turn boundaries; full turn on screen','listening_review':'not yet performed','visual_review':'not yet performed','status':'draft'}
(out/'hp-model-training-dialogue.record.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n');print(json.dumps(record,ensure_ascii=False))
