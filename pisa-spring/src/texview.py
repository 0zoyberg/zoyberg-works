from PIL import Image
Image.MAX_IMAGE_PIXELS=None
for n in('wall','arcade'):
    im=Image.open(f'tex/{n}_albedo.png'); W,H=im.size
    a=im.crop((1800,H-1300,3000,H-0)).resize((800,867)); b=im.crop((1800,0,3000,1300)).resize((800,867))
    c=Image.new('RGB',(1610,867)); c.paste(a,(0,0)); c.paste(b,(810,0)); c.save(f'test/tex_{n}.png')
