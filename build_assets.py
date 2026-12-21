"""One-time: turn the two sample card images into clean template layers (sample data erased)."""
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter
SRC_F='/mnt/user-data/uploads/Gemini_Generated_Image_684510ebc0407da9.png'
SRC_B='/mnt/user-data/uploads/Gemini_Generated_Image_684510ebc0407da9__1_.png'

def erase_text(img, rect, th, dil=4):
    x0,y0,x1,y1=rect
    sub=np.ascontiguousarray(img[y0:y1,x0:x1])
    gray=cv2.cvtColor(sub,cv2.COLOR_RGB2GRAY)
    mask=(gray<th).astype(np.uint8)*255
    mask=cv2.dilate(mask,np.ones((2*dil+1,2*dil+1),np.uint8))
    img[y0:y1,x0:x1]=cv2.inpaint(sub,mask,6,cv2.INPAINT_TELEA)

def erase_signature(img):
    """Remove the AI-drawn sample signature (blue ink) and repair the dotted line it crossed."""
    x0,y0,x1,y1=1670,1190,2110,1350
    sub=np.ascontiguousarray(img[y0:y1,x0:x1]).astype(int)
    r,g,b=sub[...,0],sub[...,1],sub[...,2]
    m=((b>r+30)&(b>70)&(r<170)).astype(np.uint8)*255
    m=cv2.dilate(m,np.ones((7,7),np.uint8))
    img[y0:y1,x0:x1]=cv2.inpaint(sub.astype(np.uint8),m,5,cv2.INPAINT_TELEA)
    img[1320:1350,1700:1745]=img[1320:1350,1745:1790]      # dotted line: 4 periods = 45 px

def restore(img, orig, rect):
    x0,y0,x1,y1=rect; img[y0:y1,x0:x1]=orig[y0:y1,x0:x1]

def fix_seal_word(img, rect, center, size, tilt):
    """Replace the Hindi word  एवं  in the seal ring with  और  (same ink colour, tiny curved-text tilt)."""
    from PIL import ImageFont
    x0,y0,x1,y1=rect
    sub=np.ascontiguousarray(img[y0:y1,x0:x1])
    gray=cv2.cvtColor(sub,cv2.COLOR_RGB2GRAY)
    m=cv2.dilate((gray<185).astype(np.uint8)*255,np.ones((3,3),np.uint8))
    img[y0:y1,x0:x1]=cv2.inpaint(sub,m,4,cv2.INPAINT_TELEA)
    # ink colour from the neighbouring ring text
    ref=img[y0-8:y1+4,x0-60:x1+60]; g=cv2.cvtColor(np.ascontiguousarray(ref),cv2.COLOR_RGB2GRAY)
    ink=np.median(ref[g<110],axis=0) if (g<110).sum()>20 else np.array([40,40,110])
    SS=10
    font=ImageFont.truetype('/usr/share/fonts/truetype/freefont/FreeSansBold.ttf',size*SS,layout_engine=ImageFont.Layout.RAQM)
    txt='\u0914\u0930'                                  # और
    bb=font.getbbox(txt,language='hi'); W,H=bb[2]-bb[0]+40,bb[3]-bb[1]+40
    layer=Image.new('L',(W,H),0); ImageDraw.Draw(layer).text((20-bb[0],20-bb[1]),txt,font=font,fill=255,language='hi')
    layer=layer.rotate(-tilt,expand=True,resample=Image.BICUBIC)
    layer=layer.resize((max(1,layer.width//SS),max(1,layer.height//SS)),Image.LANCZOS)
    a=np.array(layer.filter(ImageFilter.GaussianBlur(0.3))).astype(float)/255*1.0
    cx,cy=center; hh,ww=a.shape; X0,Y0=int(round(cx-ww/2)),int(round(cy-hh/2))
    reg=img[Y0:Y0+hh,X0:X0+ww].astype(float)
    img[Y0:Y0+hh,X0:X0+ww]=(reg*(1-a[...,None])+ink*a[...,None]).astype(np.uint8)

def rr_mask(size,box,r,ss=4):
    W,H=size; m=Image.new('L',(W*ss,H*ss),0)
    ImageDraw.Draw(m).rounded_rectangle([v*ss for v in box],radius=r*ss,fill=255)
    return m.resize((W,H),Image.LANCZOS)

# ---------- FRONT ----------
F=np.array(Image.open(SRC_F).convert('RGB'))
orig=F.copy()
rows=[(653,752),(757,855),(860,958),(963,1061),(1066,1164)]
for y0,y1 in rows: erase_text(F,(1348,y0+3,2333,y1-2),140)
erase_text(F,(1915,172,2335,234),100)            # badge "ID No. xxx"
erase_text(F,(1440,1470,2300,1574),170)           # issuing authority placeholder lines
erase_signature(F)
PH=(178,637,677,1200); PR=22
m=np.array(rr_mask(F.shape[1::-1],(PH[0],PH[1],PH[2],PH[3]),PR))[...,None]/255.0
F=(F*(1-m)+255*m).astype(np.uint8)                # white photo window
for rc in [(2281,646,2345,706),(2281,1108,2345,1172)]: restore(F,orig,rc)      # rounded table corners
fix_seal_word(F,(414,1451,429,1470),(421,1461),11,10)
Image.fromarray(F).save('assets/front_bg.png')
# label overlay ("GOVERNMENT OFFICIAL") restored on top of the photo
LB=(214,1175,642,1244); lm=rr_mask(F.shape[1::-1],LB,16)
rgba=Image.fromarray(orig).convert('RGBA'); rgba.putalpha(lm)
rgba.crop(LB).save('assets/front_label.png'); print('label box',LB)

# ---------- BACK ----------
B=np.array(Image.open(SRC_B).convert('RGB')); borig=B.copy()
cells=[(715,620,1244,691),(1666,620,2335,691),(715,695,1244,766),(1666,695,2335,766),
       (715,770,1244,883),(1666,770,2335,883),(715,887,2335,958)]
for x0,y0,x1,y1 in cells: erase_text(B,(x0+3,y0+3,x1-3,y1-2),165)
erase_text(B,(1915,172,2335,234),100)
erase_text(B,(1440,1470,2300,1574),170)
erase_signature(B)
# instruction-box bottom border: erase_signature removed it where ink crossed - rebuild from the clean part of the line
col=(borig[1200:1280,1650].astype(int)); ys=[1200+i for i,p in enumerate(col) if p[2]>p[0]+25 and p[0]<110]
ya,yb=min(ys)-6,max(ys)+7; print('box bottom border rows',ya,yb)
B[ya:yb,1664:2112]=borig[ya:yb,1650:1651]
for rc in [(2281,612,2345,672),(2281,900,2345,966)]: restore(B,borig,rc)            # rounded table corners
fix_seal_word(B,(422,1450,438,1470),(428,1461),11,6)
# header: use the front card's header block (Department of IT & Communication line)
hx0,hy0,hx1,hy1=318,110,1870,426
fm=np.zeros(F.shape[:2],np.float32); fm[hy0:hy1,hx0:hx1]=1; fm=cv2.GaussianBlur(fm,(0,0),9); fm=np.clip((fm-0.0)/1.0,0,1)
fm=np.where(fm>0.5,1.0,fm*2)[...,None]
B=(B*(1-fm)+F*fm).astype(np.uint8)
Image.fromarray(B).save('assets/back_bg.png')
print('done')
