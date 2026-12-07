"""Framed write-up images (browser window on #EDEFF2, layered shadow, faint vermilion glow, Chinese caption above),
two diagrams, and GIFs, from docs/submission/writeup-v2/raw -> docs/submission/writeup-v2/.
Run with a Python that has Pillow (the scratchpad venv): python scripts/writeup_images.py"""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/submission/writeup-v2"
RAW = OUT / "raw"
SCR = Path("/private/tmp/claude-501/-Users-abhijandyala--claude-spares-spare-3L8o7I/f27814af-90ee-445c-ba0c-056e5f12e29c/scratchpad/video")
K = 2
W, H = 1920 * K, 1080 * K
INK, FOG, SEAL, BODY, MUTE, LINE = (39, 41, 45), (237, 239, 242), (212, 64, 29), (80, 87, 97), (138, 144, 153), (222, 225, 229)
HIRA = "/System/Library/Fonts/Hiragino Sans GB.ttc"
zh = lambda s, w=6: ImageFont.truetype(HIRA, int(s * K), index=2 if w == 6 else 0)
geist = lambda w, s: ImageFont.truetype(str(SCR / f"Geist-{w}.ttf"), int(s * K))


def canvas():
    img = Image.new("RGBA", (W, H), (*FOG, 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((1250 * K, 620 * K, 2500 * K, 1600 * K), fill=(*SEAL, 30))
    return Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(240 * K)))


def caption(img, n, title, sub, x=140, y=56):
    d = ImageDraw.Draw(img)
    num = f"{n:02d}"
    d.text((x * K, (y + 4) * K), num, font=geist(500, 22), fill=SEAL)
    d.text(((x + 44) * K, y * K), title, font=zh(36), fill=INK)
    tw = d.textlength(title, font=zh(36)) / K
    d.text(((x + 44 + tw + 22) * K, (y + 9) * K), sub, font=zh(23, 3), fill=MUTE)


def window(img, shot, box, url="txtit.up.railway.app"):
    """Fit `shot` (RGBA) into box=(x, y, w, h) as a browser window with a 40 px bar."""
    bx, by, bw, bh = box
    bar, r = 40, 18
    scale = min(bw / shot.width * K, (bh - bar) / shot.height * K) / K
    ww, sh = int(shot.width * scale), int(shot.height * scale)
    wx, wy = bx + (bw - ww) // 2, by + (bh - (sh + bar)) // 2
    for dy, blur, col, a in ((2, 3, INK, 18), (26, 30, INK, 46), (64, 80, SEAL, 24)):
        s = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(s).rounded_rectangle(((wx + 14) * K, (wy + dy) * K, (wx + ww - 14) * K, (wy + sh + bar + dy) * K), r * K, fill=(*col, a))
        img.alpha_composite(s.filter(ImageFilter.GaussianBlur(blur * K)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((wx * K, wy * K, (wx + ww) * K, (wy + sh + bar) * K), r * K, fill=(247, 248, 250), outline=(39, 41, 45, 30), width=K)
    for i in range(3):
        cx = wx + 22 + i * 18
        d.ellipse((cx * K, (wy + 14) * K, (cx + 11) * K, (wy + 25) * K), fill=(217, 220, 225))
    if url:
        fu = geist(500, 15)
        uw = d.textlength(url, font=fu) / K
        ux = wx + ww / 2 - uw / 2
        d.rounded_rectangle(((ux - 16) * K, (wy + 8) * K, (ux + uw + 16) * K, (wy + 32) * K), 7 * K, fill=(236, 238, 241))
        d.text((ux * K, (wy + 11) * K), url, font=fu, fill=BODY)
    d.line((wx * K, (wy + bar - 1) * K, (wx + ww) * K, (wy + bar - 1) * K), fill=LINE, width=K)
    body = shot.resize((ww * K, sh * K), Image.LANCZOS)
    mask = Image.new("L", body.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, -r * 2 * K, body.width - 1, body.height - 1), r * K, fill=255)
    img.paste(body, (wx * K, (wy + bar) * K), mask)


def save(img, name):
    p = OUT / name
    img.convert("RGB").resize((1920, 1080), Image.LANCZOS).save(p, optimize=True)
    print(name, p.stat().st_size // 1024, "KB")


def raw(name, crop=None):
    im = Image.open(RAW / name).convert("RGBA")
    s = im.width / 1600  # raw stills are 2x of a 1600x900 viewport
    if crop:
        x, y, w, h = crop
        im = im.crop((int(x * s), int(y * s), int((x + w) * s), int((y + h) * s)))
    return im


BOX = (120, 150, 1680, 900)
SHOTS = [
    # n, file, raw, crop (css px of the 1600x900 viewport), title, subtitle
    (1, "01-首页.png", "hero.png", None, "Txtit：越打越会打的 AI 外贸业务员", "在线可用 · 无需注册 · 点「立即体验」"),
    (4, "04-知乎经验.png", "zhihu.png", (470, 0, 1130, 880), "知乎上的中国出海经验", "知乎搜索 + 知乎直答，带原帖链接"),
    (5, "05-经验来自知乎.png", "lesson.png", (560, 60, 1040, 840), "每条经验都有出处", "这条日本经验来自知乎帖子，用在了哪几通电话一目了然"),
    (6, "06-找客户.png", "match.png", (230, 0, 1370, 880), "一句话找到真实买家", "匹配度、为什么匹配、公开联系方式"),
    (7, "07-今日简报.png", "today.png", (150, 0, 1450, 880), "每天的中文「今日」简报", "谁回复了、约了什么、先做哪件事"),
    (8, "08-多语言邮件.png", "email.png", (230, 0, 1240, 880), "用买家的语言写邮件，中文对照", "老板确认后才发送；回复自动翻译、归类"),
    (9, "09-实时通话.png", "live_call.png", (420, 10, 760, 870), "实时语音通话（演练）", "日语通话，逐句中文翻译，并带着经验库里的经验"),
    (10, "10-通话之后.png", "call_detail.png", (110, 0, 1490, 880), "通话结束：摘要、待确认、用上的经验", "跟进邮件草稿等待老板确认"),
]


def framed():
    for n, name, src, crop, title, sub in SHOTS:
        img = canvas()
        caption(img, n, title, sub)
        window(img, raw(src, crop), BOX)
        save(img, name)
    # 3: the learning moment (Chinese landing film, 2x frame of a 1920 viewport)
    img = canvas()
    caption(img, 3, "越打越会打：经验从一通电话带进下一通", "北海道买家教会的事，打给另一家日本公司时就用上了")
    f = Image.open(SCR / "cover/zh/f18.png").convert("RGBA").crop((176, 628, 2440, 1900))
    window(img, f, BOX)
    save(img, "03-经验已用上.png")
    # 11: the real phone call (still from the owner's call clip)
    still = SCR / "wu_realcall.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "184", "-i", str(ROOT / "docs/video/txtit-demo-v2.mp4"), "-frames:v", "1", str(still)], check=True)
    img = canvas()
    caption(img, 11, "真实电话：Txtit 拨打了我们自己的手机", "第一句话就说明自己是 AI、通话会被转写")
    window(img, Image.open(still).convert("RGBA"), BOX, url=None)
    save(img, "11-真实电话.png")


def node(d, x, y, w, h, title, sub, num, accent=False):
    d.rounded_rectangle((x * K, y * K, (x + w) * K, (y + h) * K), 16 * K, fill=(255, 255, 255), outline=SEAL if accent else LINE, width=2 * K if accent else K)
    d.text(((x + 22) * K, (y + 20) * K), num, font=geist(500, 18), fill=SEAL)
    d.text(((x + 22) * K, (y + 50) * K), title, font=zh(34), fill=INK)
    yy = y + 104
    for line in sub:
        d.text(((x + 22) * K, yy * K), line, font=zh(19, 3), fill=BODY)
        yy += 30


def arrow(d, x1, y1, x2, y2, col=MUTE, w=2):
    d.line((x1 * K, y1 * K, x2 * K, y2 * K), fill=col, width=w * K)
    d.polygon([((x2) * K, y2 * K), ((x2 - 12) * K, (y2 - 7) * K), ((x2 - 12) * K, (y2 + 7) * K)], fill=col)


def workflow():
    img = canvas()
    caption(img, 2, "一个完整闭环：找客户 → 发邮件 → 约时间 → 打电话 → 学经验", "每通电话的经验都会带进下一次")
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    steps = [
        ("找客户", ["一句话描述买家", "调研真实公司", "说明为什么匹配", "公开联系方式"]),
        ("发邮件", ["买家的语言起草", "中文对照", "老板确认才发送", "回复自动翻译归类"]),
        ("约时间", ["双方工作时间", "马德里 10:00 =", "深圳 17:00", "发送日历邀请"]),
        ("打电话", ["实时语音，买家语言", "第一句表明是 AI", "只说老板确认的事实", "可先和 AI 买家演练"]),
        ("学经验", ["写下经验并归档", "相同加强 · 相反减弱", "知乎经验被实战印证", "下一通电话带上"]),
    ]
    x0, y0, w, h, gap = 120, 330, 300, 320, 45
    sd = ImageDraw.Draw(shadow)
    for i in range(5):
        x = x0 + i * (w + gap)
        sd.rounded_rectangle(((x + 8) * K, (y0 + 22) * K, (x + w - 8) * K, (y0 + h + 22) * K), 16 * K, fill=(39, 41, 45, 40))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(26 * K)))
    d = ImageDraw.Draw(img)
    for i, (t, sub) in enumerate(steps):
        x = x0 + i * (w + gap)
        node(d, x, y0, w, h, t, sub, f"0{i + 1}", accent=(i == 4))
        if i < 4:
            arrow(d, x + w + 8, y0 + h / 2, x + w + gap - 8, y0 + h / 2)
    # the loop back: from 学经验 to 打电话 / 找客户
    lx1, lx2, ly = x0 + 4 * (w + gap) + w / 2, x0 + w / 2, y0 + h + 70
    d.line((lx1 * K, (y0 + h) * K, lx1 * K, ly * K), fill=SEAL, width=3 * K)
    d.line((lx1 * K, ly * K, lx2 * K, ly * K), fill=SEAL, width=3 * K)
    d.line((lx2 * K, ly * K, lx2 * K, (y0 + h + 10) * K), fill=SEAL, width=3 * K)
    d.polygon([(lx2 * K, (y0 + h + 4) * K), ((lx2 - 8) * K, (y0 + h + 18) * K), ((lx2 + 8) * K, (y0 + h + 18) * K)], fill=SEAL)
    lbl = "经验库：每次对话都让下一次更好（知乎经验是第一课）"
    lw = d.textlength(lbl, font=zh(24)) / K
    mx = (lx1 + lx2) / 2 - lw / 2
    d.rectangle(((mx - 16) * K, (ly - 20) * K, (mx + lw + 16) * K, (ly + 20) * K), fill=FOG)
    d.text((mx * K, (ly - 14) * K), lbl, font=zh(24), fill=SEAL)
    d.text((120 * K, 240 * K), "老板每天从中文「今日」简报开始 · 所有邮件、邀请都由老板确认 · 不编造价格、交期、认证", font=zh(22, 3), fill=BODY)
    save(img, "02-完整闭环.png")


def box(d, x, y, w, h, t, sub, accent=False, dark=False):
    fill = INK if dark else (255, 255, 255)
    d.rounded_rectangle((x * K, y * K, (x + w) * K, (y + h) * K), 14 * K, fill=fill, outline=SEAL if accent else LINE, width=2 * K if accent else K)
    d.text(((x + 20) * K, (y + 18) * K), t, font=zh(26), fill=(255, 255, 255) if dark else INK)
    yy = y + 60
    for line in sub:
        d.text(((x + 20) * K, yy * K), line, font=zh(18, 3), fill=(200, 204, 210) if dark else BODY)
        yy += 27


def architecture():
    img = canvas()
    caption(img, 12, "技术架构", "部署在 Railway 新加坡；浏览器只访问我们自己的域名，中国大陆可直接打开")
    d = ImageDraw.Draw(img)
    # users
    box(d, 120, 230, 330, 170, "老板（浏览器）", ["React + Tailwind，中英双语", "加密 WebSocket 实时通话"])
    box(d, 120, 450, 330, 170, "海外买家（电话）", ["Twilio 电话线路", "开场先表明 AI 身份"])
    box(d, 120, 670, 330, 170, "买家（邮件）", ["Resend 收发邮件", "回复自动理解、归类"])
    # app
    d.rounded_rectangle((560 * K, 210 * K, 1290 * K, 960 * K), 20 * K, outline=(200, 204, 210), width=K)
    d.text((585 * K, 222 * K), "txtit.up.railway.app", font=geist(500, 17), fill=MUTE)
    d.text((585 * K + d.textlength("txtit.up.railway.app ", font=geist(500, 17)), 221 * K), "· 私有网络", font=zh(16, 3), fill=MUTE)
    box(d, 590, 270, 670, 120, "前端 · Caddy", ["静态页面 + 同域 /api 反向代理，无境外 CDN / 字体 / 脚本"])
    box(d, 590, 420, 670, 300, "后端 · FastAPI", ["找客户 · 外联邮件 · 排期 · 每日简报", "语音智能体：实时语音模型 + 打断处理", "通话后：摘要、待确认、跟进草稿", "学经验：相同 / 相反 / 不同 判定后合并", "安全规则：工作时间、免打扰名单、确认后发送"], accent=True)
    box(d, 590, 750, 670, 180, "经验库 · PostgreSQL + pgvector", ["国家 / 公司 / 联系人 / 通话 / 经验 = 节点", "「学到 → 用上」= 连线 · 向量检索", "可导出为 Obsidian 笔记"])
    # external
    box(d, 1400, 230, 400, 200, "知乎", ["知乎搜索：出口商帖子", "知乎直答：国家注意事项", "每条经验保留原帖链接"], accent=True)
    box(d, 1400, 470, 400, 170, "大模型", ["推理、写作、翻译", "实时语音模型（通话）"])
    box(d, 1400, 680, 400, 170, "全网搜索", ["调研真实公司", "公开商务联系方式"])
    arrow(d, 455, 315, 585, 330)
    arrow(d, 455, 535, 585, 535)
    arrow(d, 455, 755, 585, 660)
    for y1, y2 in ((392, 418), (722, 748)):  # front end -> back end -> playbook
        d.line((925 * K, y1 * K, 925 * K, y2 * K), fill=MUTE, width=2 * K)
        d.polygon([(925 * K, (y2 + 2) * K), (918 * K, (y2 - 10) * K), (932 * K, (y2 - 10) * K)], fill=MUTE)
    arrow(d, 1265, 450, 1395, 330, col=SEAL)
    arrow(d, 1265, 555, 1395, 555)
    arrow(d, 1265, 680, 1395, 765)
    save(img, "12-技术架构.png")


def gif(src, name, ss, t, crop, speed=1.0, width=960, fps=12):
    x, y, w, h = crop
    pal = SCR / f"pal_{name}.png"
    vf = f"setpts=PTS/{speed},crop={w}:{h}:{x}:{y},fps={fps},scale={width}:-1:flags=lanczos"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", str(t * speed), "-i", str(src), "-vf", vf + ",palettegen=max_colors=128:stats_mode=diff", str(pal)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", str(t * speed), "-i", str(src), "-i", str(pal), "-lavfi",
                    vf + " [v]; [v][1:v] paletteuse=dither=sierra2_4a:diff_mode=rectangle", str(OUT / name)], check=True)
    print(name, (OUT / name).stat().st_size // 1024, "KB")


def gifs():
    gif(RAW / "learning_zh.mp4", "动图1-经验带进下一通电话.gif", 6.5, 11, (40, 250, 1100, 640), width=860)
    gif(RAW / "rehearsal_zh.mp4", "动图2-实时通话逐句翻译.gif", 22, 10, (440, 90, 720, 800), speed=1.5, width=720)
    gif(RAW / "zhihu_zh.mp4", "动图3-知乎经验.gif", 0, 9, (470, 60, 1130, 700))


if __name__ == "__main__":
    import sys
    want = sys.argv[1:] or ["framed", "diagrams", "gifs"]
    if "framed" in want:
        framed()
    if "diagrams" in want:
        workflow()
        architecture()
    if "gifs" in want:
        gifs()
