import sys,os; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import steam,numpy as np
for f in (118,):
    steam.make(f,'wall','build/steam/tmp.vdb',.024); a=np.load('build/steam_wall.npy'); print(f,'line integral p50/p90/p99/max along x',a[0].round(4),'along y',a[1].round(4))
    for d in (2,4,6,8): print('   density',d,'opacity p90/p99 along y',(1-np.exp(-a[1][1:3]*d)).round(2))
