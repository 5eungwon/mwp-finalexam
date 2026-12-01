"""Join genuine recorded clips. No synthetic UI, drawn overlay or frozen images."""
import json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];cap=ROOT/'.build/capture';out=ROOT/'deliverables/demo.mp4';out.parent.mkdir(exist_ok=True)
ffmpeg='/opt/homebrew/bin/ffmpeg';ffprobe='/opt/homebrew/bin/ffprobe'
clips=[('final-edge-take2.mov',30),('final-cloud-window.mov',25),('final-android.mp4',65)]
for name,_ in clips:
    if not (cap/name).exists():raise SystemExit('Missing actual recording: '+name)
command=[ffmpeg,'-y']
for name,_ in clips:command+=['-i',str(cap/name)]
chains=[]
for i,(_,duration) in enumerate(clips):
    chains.append(f'[{i}:v]trim=duration={duration},setpts=PTS-STARTPTS,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24[v{i}]')
chains.append('[v0][v1][v2]concat=n=3:v=1:a=0[out]')
command+=['-filter_complex',';'.join(chains),'-map','[out]','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart','-an',str(out)]
with (cap/'encode.log').open('w') as log:subprocess.run(command,check=True,stdout=log,stderr=log)
probe=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_entries','format=duration,size:stream=codec_name,width,height','-of','json',str(out)]))
assert 60<=float(probe['format']['duration'])<=180
manifest={'actual_recordings':True,'edits':'sequential cuts, proportional scale and black padding only; no fabricated UI or overlays','audio':False,'chapters_seconds':{'Edge':0,'PythonAnywhere':30,'Android':55},'source_clips':[{'name':n,'max_seconds':s} for n,s in clips],'probe':probe,'event':json.loads((ROOT/'docs/verification/demo-event.json').read_text())}
(ROOT/'docs/verification/demo-video.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));print('Actual demo:',probe['format']['duration'],'seconds,',probe['format']['size'],'bytes')
