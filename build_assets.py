"""One-time: turn the two sample card images into clean template layers (sample data erased)."""
import cv2, numpy as np
from PIL import Image, ImageDraw
SRC_F='/mnt/user-data/uploads/Gemini_Generated_Image_684510ebc0407da9.png'
SRC_B='/mnt/user-data/uploads/Gemini_Generated_Image_684510ebc0407da9__1_.png'

def erase_text(img, rect, th, dil=4):
    x0,y0,x1,y1=rect
    sub=np.ascontiguousarray(img[y0:y1,x0:x1])
    gray=cv2.cvtColor(sub,cv2.COLOR_RGB2GRAY)
    mask=(gray<th).astype(np.uint8)*255
    mask=cv2.dilate(mask,np.ones((2*dil+1,2*dil+1),np.uint8))
    img[y0:y1,x0:x1]=cv2.inpaint(sub,mask,6,cv2.INPAINT_TELEA)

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
PH=(178,637,677,1200); PR=22
m=np.array(rr_mask(F.shape[1::-1],(PH[0],PH[1],PH[2],PH[3]),PR))[...,None]/255.0
F=(F*(1-m)+255*m).astype(np.uint8)                # white photo window
Image.fromarray(F).save('assets/front_bg.png')
# label overlay ("GOVERNMENT OFFICIAL") restored on top of the photo
LB=(214,1175,642,1244); lm=rr_mask(F.shape[1::-1],LB,16)
rgba=Image.fromarray(orig).convert('RGBA'); rgba.putalpha(lm)
rgba.crop(LB).save('assets/front_label.png'); print('label box',LB)

# ---------- BACK ----------
B=np.array(Image.open(SRC_B).convert('RGB'))
cells=[(715,620,1244,691),(1666,620,2335,691),(715,695,1244,766),(1666,695,2335,766),
       (715,770,1244,883),(1666,770,2335,883),(715,887,2335,986)]
for x0,y0,x1,y1 in cells: erase_text(B,(x0+3,y0+3,x1-3,y1-2),165)
erase_text(B,(1915,172,2335,234),100)
erase_text(B,(1440,1470,2300,1574),170)
Image.fromarray(B).save('assets/back_bg.png')
print('done')
