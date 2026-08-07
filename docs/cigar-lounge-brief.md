# Cigar Lounge 背景 · 生成 Brief（AI 生图用）

> 用途：大师圆桌辩论区块（DebateSection）背景图，替换/升级现有 SVG 手绘版（`frontend/public/bg-cigarroom.svg`）。
> 参照：四位大师肖像同风格——**AI 生成的暖调古典油画**（见 `frontend/public/portraits/*-v2.jpg`）。

---

## 1. 画面规格（必读）

| 项 | 要求 |
|----|------|
| **尺寸** | 2560 × 1120 px（16:7 横版全景）⚠️ 区块是横向的，**必须横版**，不能用 9:16 竖版 |
| **格式** | JPG / WebP，导出质量 85，目标 < 800KB（首屏性能） |
| **风格** | 19 世纪英式绅士俱乐部/雪茄室，暗调古典油画，伦勃朗式布光（暖金侧光 + 深色阴影） |
| **氛围** | 沉稳、考究、微醺的烟雾感；**暗**（画面平均亮度 ≤ 40%），因为我们会在上面叠 60% 暗色遮罩放文字/卡片 |
| **画风** | 与大师肖像一致的厚涂笔触油画质感（有可见笔触、颜料堆叠感），不要写实摄影 |
| **文字** | **严禁任何文字/标志/水印**（画面里不能出现字母、数字、店铺招牌） |

## 2. 画面内容（核心元素，从近到远）

**前景（底部 20%）**
- 一张深色实木圆桌的边缘入画（供 4 位大师"围坐"的暗示）
- 桌上细节：1 支点燃的雪茄（烟头有暗红余烬）、铜质烟灰缸、一杯琥珀色威士忌（低球杯）、一本合上的皮质笔记本
- 一缕**雪茄青烟**从桌上升起，弯曲蜿蜒（烟雾要半透明、有层次）

**中景（中部 50%）— 背景主体的留白区**
- ⚠️ **中部 40% 区域保持空旷**（暗色虚化的木墙即可）：前端要把 4 张大师卡片以 2×2 网格叠在这里，背景不能有清晰的家具/人物抢戏
- 左右两侧可各放：高背真皮扶手椅（暗红或深绿皮革、黄铜铆钉）的**虚化背影**、落地黄铜台灯（亮着暖光）
- 远景：装裱的古典油画或深色书柜/酒柜的**虚化剪影**，细节模糊处理

**顶部（30%）**
- 天花板：深色木质吊顶 + 一盏黄铜吊灯的**光晕**（不要拍清灯本身，只要光）
- 烟雾缭绕于光晕之中

## 3. 调色板

| 色 | 用途 |
|----|------|
| 深胡桃木 `#1a0d05` ~ `#3a2110` | 主基调（木饰面、地板） |
| 琥珀金 `#c9962e` ~ `#f0d9a8` | 灯光、高光、黄铜 |
| 暗红皮革 `#5a2d1a` | 座椅、装饰 |
| 烟青灰白 `#d9c8a8`（低透明度） | 烟雾 |
| 全图四角 **暗角晕影** | 边缘压暗 40-50%，聚焦中央 |

## 4. 构图规则（与前端适配）

1. **中央 40% 横向区域必须纯净**：4 张卡片（每张约 420×460px）会以 2×2 叠放在中心偏下，背景此区域保持暗、虚、空
2. 标题区在左上角（前端会放"大师圆桌辩论"），此区域允许有吊灯光晕
3. 底部 1/4 可放圆桌边缘与雪茄（增加氛围，不遮挡卡片文字）
4. 光线方向：从顶部中央吊灯向下洒落，桌面为焦点
5. 不要出现人脸/人物正面特写；最多远处虚化的交谈绅士剪影（可选）

## 5. 负面清单（Negative Prompt）

```
text, watermark, logo, signature, people's faces, sharp faces, bright daylight,
white background, cartoon, anime, low quality, jpeg artifacts, oversaturated,
cluttered composition, modern office, neon lights, screen, windows,
crowded furniture, books with readable text, bright vignette
```

## 6. 可直接粘贴的生成 Prompt（中英）

**英文版（推荐喂给 Midjourney/SD/DALL·E）：**

```
Antique English gentleman's cigar lounge, 19th century, dark walnut wood
panelling walls with vertical panels, warm amber chandelier glow from above,
soft haze of cigar smoke swirling in the light, a round mahogany table edge
in the foreground with a lit cigar with glowing ember, brass ashtray, amber
whiskey glass, leather-bound notebook, blurred high-back leather armchairs
and dim brass floor lamps on both sides, bookshelves and framed paintings
blurred in the background, open dark center area with empty dark blurred
wood wall, painterly oil painting style with visible brushstrokes like a
Rembrandt portrait, chiaroscuro lighting, dark moody atmosphere, deep
shadows, subtle vignette, cinematic, ultra detailed, no text, 16:7 wide
panorama, 2560x1120
```

**中文版：**

```
19世纪英式绅士雪茄房，深胡桃木竖条纹护墙板，暖琥珀色吊灯柔光从顶部
洒下，雪茄青烟在光中缭绕，前景圆桌边缘上放着一支烟头余烬微亮的雪茄、
黄铜烟灰缸、琥珀色威士忌杯、皮面笔记本；两侧虚化的高背皮革扶手椅与
昏暗黄铜落地灯；背景书柜与装裱油画虚化；画面中央保持空旷的暗色虚化
木墙；伦勃朗式明暗布光的古典油画厚涂笔触质感；整体暗调、雾气氤氲、
四角暗角；无任何文字；16:7 横版全景
```

---

## 7. 生成后接入步骤

1. 图片存为 `frontend/public/bg-cigarroom.jpg`（替换或并存于 SVG 版）
2. 改 `frontend/src/styles/app.css` 中 `.debate-section` 的 background：
   ```css
   background:
     linear-gradient(180deg, rgba(10,7,4,0.60), rgba(8,6,3,0.80)),
     url(/bg-cigarroom.jpg) center / cover no-repeat;
   ```
   （遮罩透明度可微调 0.5~0.7，取决于图的实际亮度）
3. 若新图与版面不符（卡片区太杂），优先调 Negative Prompt 里的
   `cluttered composition`，其次加宽"中央留空"要求，最后才提亮画面
4. 上线前用移动端（375px 宽）检查一次：图片 center/cover 裁剪后，中央区域依然纯净
