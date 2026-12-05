from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageColor
from pathlib import Path
import numpy as np, math, json, zipfile, collections, argparse
from functools import lru_cache
PROJECT = Path(__file__).resolve().parent
ap=argparse.ArgumentParser(description='Render eight editable LINER NOTES posters')
ap.add_argument('--data', type=Path, default=PROJECT/'data/example.json')
ap.add_argument('--root', type=Path, default=PROJECT/'assets', help='Artwork root')
ap.add_argument('--output', type=Path, default=PROJECT/'output')
ap.add_argument('--sans-font', type=Path)
ap.add_argument('--cjk-font', type=Path)
args=ap.parse_args()
cfg=json.loads(args.data.read_text())
from scripts.validate_data import validate
validate(cfg)
root=args.root;out=args.output;out.mkdir(parents=True,exist_ok=True)
W,H=1080,1350;S=2
sans=args.sans_font or Path('/System/Library/Fonts/SFNS.ttf')
candidates=[Path('/System/Library/Fonts/PingFang.ttc')]
candidates+=list(Path('/System/Library/AssetsV2').glob('**/PingFang.ttc'))
cjk=args.cjk_font or next((p for p in candidates if p.is_file()), candidates[0])
if not sans.is_file() or not cjk.is_file():
    ap.error('SF Pro / PingFang not found. On macOS enable system fonts; elsewhere pass --sans-font and --cjk-font to licensed font files.')
def cjk_face(bold):
    desired=('PingFang SC','Semibold' if bold else 'Regular')
    for i in range(32):
        try:
            if ImageFont.truetype(str(cjk),20,index=i).getname()==desired:return i
        except OSError:break
    return 0
CJK_FACES={b:cjk_face(b) for b in (False,True)}
@lru_cache(None)
def font(n,b=False,z=False):
    if z:
        result = ImageFont.truetype(str(cjk), int(n*S), index=CJK_FACES[b])
    else:
        result = ImageFont.truetype(str(sans), int(n*S))
        if result.getname()[0] == 'System Font':
            result.set_variation_by_axes([100, max(17, min(96, n)), 400, 700 if b else 400])
    return result
def zh(t):return any(ord(c)>0x2e80 for c in t)
def tx(t,x,y,n=35,c=None,b=False,anchor='lt',mw=None):
 c=c or FG; f=font(n,b,zh(t))
 while mw and d.textlength(t,font=f)>mw*S and n>12:n-=1;f=font(n,b,zh(t))
 d.text((int(x*S),int(y*S)),t,font=f,fill=c,anchor=anchor)
vertical_alignment_checks = []
def centered_text_block(lines, top, bottom):
    # Measure the painted glyphs, preserving left alignment and existing line gaps.
    measured = []
    for text, relative_y, size, color, bold in lines:
        fitted_size = size
        face = font(fitted_size, bold, zh(text))
        while d.textlength(text, font=face) > 952*S and fitted_size > 12:
            fitted_size -= 1
            face = font(fitted_size, bold, zh(text))
        bounds = d.textbbox((0, relative_y*S), text, font=face, anchor='lt')
        measured.append((text, relative_y, fitted_size, color, bold, face, bounds))
    glyph_top = min(item[-1][1] for item in measured)
    glyph_bottom = max(item[-1][3] for item in measured)
    center = (top + bottom)*S/2
    offset = (center - (glyph_top + glyph_bottom)/2)/S
    rendered_bounds = []
    for text, relative_y, size, color, bold, face, bounds in measured:
        y = offset + relative_y
        tx(text, 64, y, size, color, bold, mw=952)
        rendered_bounds.append(d.textbbox((64*S, int(y*S)), text, font=face, anchor='lt'))
    actual_top = min(bounds[1] for bounds in rendered_bounds)
    actual_bottom = max(bounds[3] for bounds in rendered_bounds)
    upper_gap = actual_top - top*S
    lower_gap = bottom*S - actual_bottom
    assert abs(upper_gap - lower_gap) <= 1
    vertical_alignment_checks.append(dict(poster=NUM, upper_gap_px=upper_gap, lower_gap_px=lower_gap))

def ln(x1,y1,x2,y2,c=None,w=1):d.line((x1*S,y1*S,x2*S,y2*S),fill=c or MUT,width=max(1,int(w*S)))
def rect(x,y,w,h,c,r=0):
 box=(x*S,y*S,(x+w)*S,(y+h)*S)
 if r:d.rounded_rectangle(box,r*S,fill=c)
 else:d.rectangle(box,fill=c)
def art(p,x,y,w,h=None,preserve_ratio=True):
 h=h or w
 a=Image.open(root/p).convert('RGB')
 if preserve_ratio:
  a=ImageOps.contain(a,(int(w*S),int(h*S)),Image.Resampling.LANCZOS)
  target_x=round(x*S+(w*S-a.width)/2)
  target_y=round(y*S+(h*S-a.height)/2)
  im.paste(a,(target_x,target_y))
 else:
  a=ImageOps.fit(a,(int(w*S),int(h*S)),Image.Resampling.LANCZOS)
  im.paste(a,(int(x*S),int(y*S)))
def catalog(n):return f'artwork/catalog/album-{n}.jpg'
def alb(n):return f'artwork/albums/{n}.jpg'
def page(n,bg,glow,fg,mut,accent,section):
 global im,d,FG,MUT,ACC,NUM,SECTION
 FG,MUT,ACC,NUM,SECTION=fg,mut,accent,n,section
 a=np.array(ImageColor.getrgb(bg));b=np.array(ImageColor.getrgb(glow)); yy,xx=np.ogrid[:H*S,:W*S];r=np.sqrt(((xx/(W*S)-.86)*1.02)**2+((yy/(H*S)-.24)*.95)**2);q=np.clip(1-r,0,1)**2*.84;im=Image.fromarray(np.uint8(a[None,None,:]*(1-q[:,:,None])+b[None,None,:]*q[:,:,None]),'RGB');d=ImageDraw.Draw(im)
 tx('APPLE MUSIC REPLAY',64,49,25,FG,True);tx(f"{cfg['year']} / {n:02}",1016,49,25,FG,True,'rt');ln(64,100,1016,100,MUT)
 # consistent small record-groove signature on every page, in the top-right margin
 for i in range(4):
  r=9+i*6;d.arc(((1000-r)*S,(125-r)*S,(1000+r)*S,(125+r)*S),192,303,fill=MUT,width=S)
 tx(section,64,1295,19,MUT,True);tx('LINER NOTES',1016,1295,19,MUT,True,'rt');ln(64,1276,1016,1276,MUT)
def title(a,b=None,sz=112,sz2=None):
 tx(a,58,146,sz,FG,True,mw=960)
 if b:tx(b,58,268,sz2 or sz,FG,True,mw=960)
def sub(t,y=400):tx(t,64,y,53,FG,True,mw=952)
def save(name):
 p=out/f'{NUM:02}-{name}.png';im.save(p,compress_level=4)
def three(items,y=560,w=296):
 for i,(p,a,b,c) in enumerate(items):
  x=64+i*328;art(p,x,y,w,preserve_ratio=True);tx(a,x,y+w+24,34,FG,True,mw=w);tx(b,x,y+w+73,28,FG,mw=w);tx(c,x,y+w+115,23,MUT,mw=w)
def centered_stat_row(value, label, top=1135, bottom=1275):
    center = (top + bottom)*S/2
    centers = []
    for text, x, size, color, bold, anchor in [
        (value, 64, 60, FG, True, 'lt'),
        (label, 1016, 27, MUT, False, 'rt'),
    ]:
        face = font(size, bold, zh(text))
        bounds = d.textbbox((0, 0), text, font=face, anchor=anchor)
        y = int(center - (bounds[1]+bounds[3])/2)
        tx(text, x, y/S, size, color, bold, anchor)
        actual = d.textbbox((x*S,y), text, font=face, anchor=anchor)
        centers.append((actual[1]+actual[3])/2)
    assert max(centers)-min(centers) <= 1
    vertical_alignment_checks.append(dict(poster=NUM, stat_centers_px=centers, target_center_px=center))

def annual_artist_block(items, top, bottom):
    images = [Image.open(root/path).convert('RGB') for path,name,detail in items]
    # Use one common image height that fits every original aspect ratio in its column.
    cover_height = int(min(296*S*image.height/image.width for image in images))
    name_offset = cover_height + 24*S
    detail_offset = cover_height + 73*S
    block_bottom = max(
        d.textbbox((0,detail_offset),detail,font=font(28,False,zh(detail)),anchor='lt')[3]
        for path,name,detail in items
    )
    start = round((top*S+bottom*S-block_bottom)/2)
    rendered_bottoms = []
    for i, ((path,name,detail),image) in enumerate(zip(items, images)):
        x = (64+i*328)*S
        width = round(cover_height*image.width/image.height)
        assert width <= 296*S
        resized = image.resize((width,cover_height),Image.Resampling.LANCZOS)
        im.paste(resized,(x,start))
        tx(name,x/S,(start+name_offset)/S,34,FG,True,mw=296)
        tx(detail,x/S,(start+detail_offset)/S,28,FG,mw=296)
        bounds = d.textbbox((x,start+detail_offset),detail,font=font(28,False,zh(detail)),anchor='lt')
        rendered_bottoms.append(bounds[3])
    upper_gap = start-top*S
    lower_gap = bottom*S-max(rendered_bottoms)
    assert abs(upper_gap-lower_gap) <= 1
    vertical_alignment_checks.append(dict(poster=NUM,cover_height_px=cover_height,
        cover_top_px=start,upper_gap_px=upper_gap,lower_gap_px=lower_gap))

def centered_artist_ranking(rows, top, bottom):
    cover_width = 110*S
    row_step = 139*S
    prepared = []
    for i, (name, value, path) in enumerate(rows):
        image = Image.open(root/path).convert('RGB')
        height = round(cover_width*image.height/image.width)
        y = round(i*row_step+55*S-height/2)
        prepared.append((name,value,image,height,y))
    block_top = min(row[4] for row in prepared)
    block_bottom = max(row[4]+row[3] for row in prepared)
    start = round((top*S+bottom*S-block_top-block_bottom)/2)
    for i, (name,value,image,height,y) in enumerate(prepared):
        im.paste(image.resize((cover_width,height),Image.Resampling.LANCZOS),(64*S,start+y))
        row_y = (start+i*row_step)/S
        tx(f'{i+1:02}',199,row_y+8,27,MUT,True)
        tx(name,263,row_y+5,42,FG,True)
        ln(263,row_y+82,993,row_y+82,'#674966',.75)  # Ordinal curation, not a quantitative score
    upper_gap = start+block_top-top*S
    lower_gap = bottom*S-start-block_bottom
    assert abs(upper_gap-lower_gap) <= 1
    vertical_alignment_checks.append(dict(poster=NUM,cover_width_px=cover_width,
        upper_gap_px=upper_gap,lower_gap_px=lower_gap))

def artist_grid(primary,secondary,name1,name2,stat,stat_label,caption1,caption2):
 # identical geometry for the two artist profiles
 art(primary,64,525,562);art(secondary,650,525,366)
 tx(name1,64,1108,29,FG,True,mw=562);tx(name2,650,909,25,FG,True,mw=366)
 tx(stat,645,969,65,FG,True,mw=375);tx(stat_label,650,1048,25,MUT,mw=366)
 ln(64,1157,1016,1157,MUT);tx(caption1,64,1181,34,FG,True,mw=952);tx(caption2,64,1229,24,MUT,mw=952)
# 01
page(1,'#191318','#9A382F','#FFF0DE','#DAB8A3','#EDB17E',f"YOUR YEAR IN SOUND / 截至 {cfg['as_of']}")
title('YOUR YEAR','IN SOUND');tx(f"{cfg['annual_minutes']:,}",54,410,178,FG,True,mw=955);tx('分钟',64,588,43,FG,True);tx(f"{cfg['annual_minutes']/1440:.1f} 个昼夜  世界自带配乐",64,654,48,FG,True,mw=952)
subtitle_bottom = d.textbbox((64*S,654*S),f"{cfg['annual_minutes']/1440:.1f} 个昼夜  世界自带配乐",font=font(48,True,True),anchor='lt')[3]/S
annual_artist_block([(a['cover'],a['name'],f"年度 NO {a['rank']}") for a in cfg['annual_artists']],subtitle_bottom,1276)
save('your-year')
# 02
page(2,'#251B3B','#955072','#FFF0F1','#D5AAC9','#F4AEC7','HEAVY ROTATION / 年度个人排行')
title('HEAVY','ROTATION');sub('声音 自有惯性',390)
rows=[(a['name'],1,a['cover']) for a in cfg['personal_ranking']['artists']]
ranking_top = d.textbbox((64*S,390*S),'声音 自有惯性',font=font(53,True,True),anchor='lt')[3]/S
centered_artist_ranking(rows,ranking_top,1276)
save('heavy-rotation')
# 03
page(3,'#16242B','#335257','#F1F0E5','#ACC1BF','#9DCBBB','TASTE IN MOTION / 月度前五艺人份额')
title('TASTE IN','MOTION');sub('越听 越开阔',390)
vals=[round(m['top_five_minutes']/m['total_minutes']*100,1) for m in cfg['monthly_artists']]
axis_max=max(60,math.ceil(max(vals)/20)*20);bar_scale=432/axis_max
for v in range(20,axis_max+1,20):ln(64,1000-v*bar_scale,1016,1000-v*bar_scale,'#516365')
for i,v in enumerate(vals):
 x=64+i*88;h=v*bar_scale;rect(x,1000-h,58,h,'#D6A577' if i<7 else ACC,4);tx(f'{i+1:02}',x+29,1025,22,MUT,False,'mt')
peak_index=max(range(len(vals)),key=vals.__getitem__)
tx(f'{max(vals):.1f}%',64+88*peak_index+29,1000-max(vals)*bar_scale-48,34,'#F0C291',True,'mt');tx(f'{vals[-1]:.1f}%',1016,1000-vals[-1]*bar_scale-50,34,ACC,True,'rt');tx('年初的主角还在',64,1115,44,FG,True);tx('近来的舞台却更大了',64,1180,44,FG,True);save('taste-in-motion')
# 04 original artist layout restored
page(4,'#E5D8B9','#E5D8B9','#283C32','#53675A','#30483B',' / '.join(f"{int(m['period'][-2:])} 月 #{m['rank']}" for m in cfg['new_obsession']['chart_months']))
# remove top corner signature for matching pair using same header as V4
rect(950,103,66,40,'#E5D8B9')
title('NEW','OBSESSION',128,105)
tx(cfg['new_obsession']['name'],63,397,79,FG,True);tx(cfg['new_obsession']['subtitle'],64,503,45,FG,True,mw=952)
art(cfg['new_obsession']['covers'][0],64,590,545,preserve_ratio=True);art(cfg['new_obsession']['covers'][1],626,590,390,preserve_ratio=True)
rect(626,999,390,136,'#30483B',4);tx(f"{cfg['new_obsession']['library_additions']} 首",646,1014,58,'#F3E7CE',True);tx(f"{int(cfg['new_obsession']['library_additions_since'][5:7])} 月以来新增曲库",647,1090,24,'#E0D8BF')
centered_stat_row(f"{sum(m['minutes'] for m in cfg['new_obsession']['chart_months']):,} min",'9–11 月上榜时长')
save('new-obsession')
# 05
page(5,'#182731','#45526E','#F1EDE5','#B7C7CD','#C4CFDF','SIDE B / 私人音乐策展')
title('SIDE B',None,145);tx('榜单之外',64,316,76,FG,True);sub('吉他、细语、电子乐 各有回响',427)
three([(a['cover'],a['name'],a['album'],a['description']) for a in cfg['side_b']],y=553)
ln(64,1047,1016,1047,MUT)
centered_text_block([
    ('从秋天开始', 0, 43, FG, True),
    ('这些声音一直没有退场', 60, 43, FG, True),
], 1047, 1276)
save('side-b')
# 06
page(6,'#29213E','#65517E','#FAEAF2','#D6C2DA','#E8C2E0','NOVEMBER / 月度歌曲榜前四')
title('NOVEMBER','WITHOUT BORDERS',109,87);sub('四种声音萦绕不绝',390)
items=[(a['cover'],a['name'],a['title_lines'],a['genre_note']) for a in cfg['november_songs']]
for i,(p,n,ls,tag) in enumerate(items):
 x=64+i%2*489;y=515+i//2*333;art(p,x,y,260);tx(f'0{i+1}',x+280,y+3,23,MUT,True);tx(n,x+280,y+50,27,FG,True,mw=184)
 for j,t in enumerate(ls):tx(t,x+280,y+97+j*32,24,FG,mw=184)
 tx(tag,x+280,y+221,21,MUT,mw=184)
ln(64,1157,1016,1157,MUT)
centered_text_block([('一张月榜  四个音乐世界', 0, 44, FG, True)], 1157, 1276)
save('november-without-borders')
# 07 warm gradient, preserve V4 layout and actual cover assets
page(7,'#17100E','#814C2C','#FCE5CB','#F4D2B2','#4B2B20',f"11 月艺人 #{cfg['spotlight']['november_rank']} / ARTIST SPOTLIGHT")
# V4 original gradient and typography, no punctuation in titles and subtitles
FG,MUT,ACC='#FCE5CB','#F4D2B2','#4B2B20'
a=np.array(ImageColor.getrgb('#17100E'));b=np.array(ImageColor.getrgb('#814C2C'));yy,xx=np.ogrid[:H*S,:W*S];q=np.clip(1-np.sqrt(((xx/(W*S)-.79)*.9)**2+((yy/(H*S)-.40)*.9)**2),0,1)**2
im=Image.fromarray(np.uint8(a[None,None,:]*(1-q[:,:,None])+b[None,None,:]*q[:,:,None]),'RGB');d=ImageDraw.Draw(im)
tx('APPLE MUSIC REPLAY',64,53,26,FG,True);tx(f"{cfg['year']} / 07",1016,53,25,FG,True,'rt');ln(64,100,1016,100,MUT)
tx('ONE DAY',55,146,128,FG,True,mw=966);tx('ALL YEAR',56,262,105,FG,True,mw=966)
tx(cfg['spotlight']['display_name'],63,397,79,FG,True,mw=952);tx('从年初 一直听到现在',64,503,45,FG,True,mw=952)
art(cfg['spotlight']['covers'][0],64,590,545,preserve_ratio=True);art(cfg['spotlight']['covers'][1],626,590,390,preserve_ratio=True)
rect(626,999,390,136,ACC,4);tx(f"{cfg['spotlight']['top_ten_months']} / {cfg['spotlight']['available_months']}",646,1014,58,FG,True);tx('月月进入艺人 Top 10',647,1090,24,MUT,mw=350)
centered_stat_row(f"{cfg['spotlight']['official_annual_minutes']:,} min",f"个人排行 No.{cfg['spotlight']['personal_rank']}")
ln(64,1275,1016,1275,MUT);tx(f"11 月艺人 #{cfg['spotlight']['november_rank']} / ARTIST SPOTLIGHT",64,1291,19,MUT);tx('LINER NOTES',1016,1291,19,MUT,True,'rt')
save('regen-c')
# 08
page(8,'#1C2B32','#40585B','#F1E9D8','#B9CAC2','#C5B3DB','SOUND PORTRAIT / 当下音乐审美')
title('SOUND','PORTRAIT');sub(cfg['portrait']['title'],390);tx(cfg['portrait']['english_title'],64,461,32,MUT)
for i in range(18):
 a=i*math.pi/16;rx=153+i*8;ry=64+i*3;pts=[]
 for k in range(181):
  t=k*math.tau/180;u=rx*math.cos(t);v=ry*math.sin(t);pts.append(((540+u*math.cos(a)-v*math.sin(a))*S,(728+u*math.sin(a)+v*math.cos(a))*S))
 d.line(pts,fill=['#E0B28B','#AAC5AF','#9DB4D1','#C6A5C7'][i%4],width=3*S)
d.ellipse((470*S,658*S,610*S,798*S),fill='#293E45',outline='#ADC2BD',width=S);tx(str(cfg['year'])[-2:],540,728,53,FG,True,'mm');tx(cfg['portrait']['lines'][0],64,1037,65,FG,True);tx(cfg['portrait']['lines'][1],64,1116,65,FG,True);tx(cfg['portrait']['genre_notes'],64,1219,26,MUT,True,mw=950);save('sound-portrait')
# review contact sheet and ZIP
files=sorted(out.glob('[0-9][0-9]-*.png'));sheet=Image.new('RGB',(4*360+5*18,2*450+3*18),'#111114')
for i,p in enumerate(files):
 a=Image.open(p);a.thumbnail((360,450),Image.Resampling.LANCZOS);sheet.paste(a,(18+i%4*378,18+i//4*468))
sheet.save(out/'preview.jpg',quality=95)
with zipfile.ZipFile(out/'posters.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,p.name)
print([(p.name,Image.open(p).size) for p in files])

(out / "alignment-verification.json").write_text(json.dumps(vertical_alignment_checks, ensure_ascii=False, indent=2))
