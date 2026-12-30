"""Camera solve of the whole clip (every 4th frame)."""
import pycolmap,time,os
os.path.exists('sfm/db.db') and os.remove('sfm/db.db');t=time.time()
ro=pycolmap.ImageReaderOptions();ro.camera_model='SIMPLE_RADIAL'
eo=pycolmap.FeatureExtractionOptions();eo.sift.max_num_features=5000
pycolmap.extract_features('sfm/db.db','sfm/img',camera_mode=pycolmap.CameraMode.SINGLE,reader_options=ro,extraction_options=eo);print('feat',time.time()-t,flush=True)
po=pycolmap.SequentialPairingOptions();po.overlap=8;po.quadratic_overlap=True;po.loop_detection=False
pycolmap.match_sequential('sfm/db.db',pairing_options=po);print('match',time.time()-t,flush=True)
os.makedirs('sfm/out',exist_ok=True)
m=pycolmap.incremental_mapping('sfm/db.db','sfm/img','sfm/out')
for k,r in m.items():print(k,r.summary(),[c.params.tolist() for c in r.cameras.values()],flush=True)
print('done',time.time()-t)
