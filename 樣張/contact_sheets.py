from PIL import Image
from pathlib import Path
fs=sorted(Path('v2').glob('雙11開館-*.png'))
W,H=640,320
wide=[f for f in fs if Image.open(f).size[0]==2000]; sq=[f for f in fs if Image.open(f).size[0]==1000]
cols=3; rows=(len(wide)+2)//3
sheet=Image.new('RGB',(cols*W,rows*H),'white')
for i,f in enumerate(wide):
    im=Image.open(f).convert('RGB').resize((W-6,H-6)); sheet.paste(im,((i%cols)*W+3,(i//cols)*H+3))
sheet.save('../.context/v2-wide.jpg',quality=88)
sheet=Image.new('RGB',(4*480,2*480),'white')
for i,f in enumerate(sq):
    im=Image.open(f).convert('RGB').resize((474,474)); sheet.paste(im,((i%4)*480+3,(i//4)*480+3))
sheet.save('../.context/v2-sq.jpg',quality=88)
