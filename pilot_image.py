from shopvision import read

def crop_words(im,rect):
    w,h=im.size
    x,y,right,bottom=rect
    crop=im.crop((int(x*w/800),int(y*h/450),int(right*w/800),int(bottom*h/450)))
    return [(t.replace(' ',''),x+a*(right-x),y+b*(bottom-y)) for t,a,b in read(crop,'boxes')]
