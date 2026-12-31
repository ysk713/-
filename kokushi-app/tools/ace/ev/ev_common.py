import os,sys,json,glob
HERE=os.path.dirname(os.path.abspath(__file__));ACE=next(d for d in(os.path.dirname(HERE),os.path.dirname(os.path.dirname(HERE)))if os.path.exists(d+'/ace_song.py'));sys.path.insert(0,ACE)
T=os.environ['EV_TAKES'];KEY=os.environ['EV_KEY'];OLD=os.environ.get('EV_OLD')
takes=lambda:sorted(glob.glob(T+'/t*.mp3'),key=lambda f:int(os.path.basename(f)[1:-4]))
lines=lambda b:json.load(open(OLD if OLD and os.path.basename(b)=='t0' else os.environ['EV_SONGS'],encoding='utf-8'))[KEY]['lines']
