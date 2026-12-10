import { useState } from "react";
import { BUFFETT_AGENT_ID } from "./BuffettIdentity";

interface Props {
  agentId: string;
  className?: string;
}

/*
 9:16（450×800）油画风大师肖像。

 图片为 AI 生成的油画风插画，位于 public/portraits/{agentId}-v2.jpg。
 文件名带版本号以绕开 Cloudflare 静态资源缓存；换图时递增版本即可。
 加载失败自动回退到内置 SVG 插画。
*/
export default function Portrait({ agentId, className }: Props) {
  const [useArt, setUseArt] = useState(false);
  if (useArt) return <ArtPortrait agentId={agentId} className={className} />;
  return (
    <img
      className={className}
      src={`/portraits/${agentId}-v2.jpg`}
      alt={agentId}
      onError={() => setUseArt(true)}
    />
  );
}

function ArtPortrait({ agentId, className }: Props) {
  switch (agentId) {
    case "dalio":
      return <Dalio className={className} />;
    case BUFFETT_AGENT_ID:
      return <Buffett className={className} />;
    case "soros":
      return <Soros className={className} />;
    case "wood":
      return <Wood className={className} />;
    default:
      return null;
  }
}

export function PortraitTribute({ agentId }: Pick<Props, "agentId">) {
  return agentId === BUFFETT_AGENT_ID ? <span className="portrait-tribute" aria-label="纪念沃伦·巴菲特">RIP</span> : null;
}

type P = { className?: string };

/* 油画滤镜 + 渐变 defs（id 带前缀避免冲突） */
function OilDefs({ p, bg1, bg2, halo }: { p: string; bg1: string; bg2: string; halo: string }) {
  return (
    <defs>
      <linearGradient id={`${p}-bg`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor={bg1} />
        <stop offset="1" stopColor={bg2} />
      </linearGradient>
      <radialGradient id={`${p}-halo`} cx="0.5" cy="0.42" r="0.55">
        <stop offset="0" stopColor={halo} stopOpacity="0.5" />
        <stop offset="0.6" stopColor={halo} stopOpacity="0.12" />
        <stop offset="1" stopColor={halo} stopOpacity="0" />
      </radialGradient>
      {/* 肤色：左上受光、右下阴影的伦勃朗式渐变 */}
      <radialGradient id={`${p}-skin`} cx="0.38" cy="0.32" r="0.85">
        <stop offset="0" stopColor="#f7cf9e" />
        <stop offset="0.45" stopColor="#e8ad76" />
        <stop offset="0.8" stopColor="#c07f4c" />
        <stop offset="1" stopColor="#96603a" />
      </radialGradient>
      <radialGradient id={`${p}-skin-neck`} cx="0.5" cy="0.2" r="0.9">
        <stop offset="0" stopColor="#d99c62" />
        <stop offset="1" stopColor="#8a5432" />
      </radialGradient>

      {/* 油画滤镜：笔触位移 + 颜料浮雕光照 */}
      <filter id={`${p}-oil`} x="-5%" y="-5%" width="110%" height="110%">
        {/* 运笔边缘抖动 */}
        <feTurbulence type="fractalNoise" baseFrequency="0.011" numOctaves="3" seed="7" result="warp" />
        <feDisplacementMap in="SourceGraphic" in2="warp" scale="9" xChannelSelector="R" yChannelSelector="G" result="warped" />
        {/* 颜料堆叠的凹凸 */}
        <feTurbulence type="fractalNoise" baseFrequency="0.55" numOctaves="4" seed="3" result="bump" />
        <feDiffuseLighting in="bump" lighting-color="#ffffff" surfaceScale="1.9" result="relief">
          <feDistantLight azimuth="45" elevation="58" />
        </feDiffuseLighting>
        {/* 浮雕 × 颜色 = 油彩明暗 */}
        <feComposite in="relief" in2="warped" operator="arithmetic" k1="1.15" k2="0" k3="0" k4="0" result="painted" />
        {/* 保留原透明度轮廓 */}
        <feComposite in="painted" in2="warped" operator="in" />
      </filter>

      {/* 暗角 */}
      <radialGradient id={`${p}-vig`} cx="0.5" cy="0.45" r="0.75">
        <stop offset="0.55" stopColor="#000" stopOpacity="0" />
        <stop offset="1" stopColor="#000" stopOpacity="0.45" />
      </radialGradient>
    </defs>
  );
}

/* ---------------- Ray Dalio · 深青 · 海浪/罗盘/原则之光 ---------------- */
function Dalio({ className }: P) {
  const p = "d";
  return (
    <svg viewBox="0 0 450 800" className={className} preserveAspectRatio="xMidYMid slice">
      <OilDefs p={p} bg1="#0d2b3a" bg2="#1f6f8b" halo="#7fd4e8" />
      <g filter={`url(#${p}-oil)`}>
        <rect width="450" height="800" fill={`url(#${p}-bg)`} />
        <rect width="450" height="800" fill={`url(#${p}-halo)`} />
        {/* 背景大笔触海浪 */}
        <path d="M-20,640 Q110,590 240,645 T480,640 V820 H-20 Z" fill="#0a2432" />
        <path d="M-20,690 Q110,650 240,695 T480,690 V820 H-20 Z" fill="#071a26" />
        {/* 身体 */}
        <path d="M225,470 C150,470 105,540 100,800 L350,800 C345,540 300,470 225,470 Z" fill="#0e2f40" />
        {/* 衬衫+领带 */}
        <path d="M205,505 L225,560 L245,505 L247,650 L203,650 Z" fill="#dfe9ee" />
        <path d="M221,556 L229,556 L233,650 L217,650 Z" fill="#a63c34" />
        {/* 脖子 */}
        <rect x="200" y="420" width="50" height="72" rx="20" fill={`url(#${p}-skin-neck)`} />
        {/* 头（光头） */}
        <ellipse cx="225" cy="338" rx="88" ry="106" fill={`url(#${p}-skin)`} />
        {/* 面部阴影塑形 */}
        <ellipse cx="272" cy="380" rx="30" ry="42" fill="#a86a3e" opacity="0.35" />
        <ellipse cx="178" cy="380" rx="26" ry="40" fill="#b87a4a" opacity="0.25" />
        {/* 耳 */}
        <ellipse cx="139" cy="350" rx="14" ry="20" fill="#c98d55" />
        <ellipse cx="311" cy="350" rx="14" ry="20" fill="#b87a48" />
        {/* 眉 */}
        <path d="M168,318 q22,-14 44,-4" stroke="#6e4520" strokeWidth="7.5" fill="none" strokeLinecap="round" />
        <path d="M238,314 q22,-10 44,4" stroke="#6e4520" strokeWidth="7.5" fill="none" strokeLinecap="round" />
        {/* 眼镜 */}
        <circle cx="188" cy="345" r="27" fill="rgba(200,230,245,0.18)" stroke="#e9d8a6" strokeWidth="4" />
        <circle cx="262" cy="345" r="27" fill="rgba(200,230,245,0.18)" stroke="#e9d8a6" strokeWidth="4" />
        <path d="M215,345 h20 M161,340 l-20,-6 M289,340 l20,-6" stroke="#e9d8a6" strokeWidth="4" />
        <circle cx="188" cy="347" r="5.5" fill="#241a12" />
        <circle cx="262" cy="347" r="5.5" fill="#241a12" />
        {/* 鼻 */}
        <path d="M225,350 q6,25 -4,38 q6,6 14,2" stroke="#a86a3e" strokeWidth="5" fill="none" strokeLinecap="round" />
        <path d="M231,352 q4,20 -2,34" stroke="#f2c491" strokeWidth="3" fill="none" strokeLinecap="round" opacity="0.7" />
        {/* 微笑 */}
        <path d="M198,415 q27,18 54,0" stroke="#8f5636" strokeWidth="7" fill="none" strokeLinecap="round" />
        {/* 罗盘（全天候） */}
        <g transform="translate(368,120)" opacity="0.9">
          <circle r="42" fill="none" stroke="#ffd166" strokeWidth="3" />
          <polygon points="0,-30 8,0 0,30 -8,0" fill="#ffd166" />
          <polygon points="-30,0 0,8 30,0 0,-8" fill="#ffd166" opacity="0.6" />
        </g>
      </g>
      <text x="30" y="768" fill="#9ecfe0" fontSize="19" fontFamily="Georgia" fontStyle="italic" opacity="0.85">Radical Truth · Radical Transparency</text>
      <rect width="450" height="800" fill={`url(#${p}-vig)`} />
    </svg>
  );
}

/* ---------------- Warren Buffett · 琥珀金 · 价值/K线/可乐 ---------------- */
function Buffett({ className }: P) {
  const p = "b";
  return (
    <svg viewBox="0 0 450 800" className={className} preserveAspectRatio="xMidYMid slice">
      <OilDefs p={p} bg1="#2e1d04" bg2="#a3540c" halo="#ffd98a" />
      <g filter={`url(#${p}-oil)`}>
        <rect width="450" height="800" fill={`url(#${p}-bg)`} />
        <rect width="450" height="800" fill={`url(#${p}-halo)`} />
        {/* 背景大笔触 K 线 */}
        {[40, 100, 160, 220, 280, 340].map((x, i) => (
          <rect key={i} x={x} y={110 + (i % 3) * 55} width="30" height={130 - (i % 3) * 25} fill={i % 2 ? "#8f1d1d" : "#1d6b3a"} opacity="0.35" />
        ))}
        {/* 身体 西装 */}
        <path d="M225,480 C145,480 100,555 95,800 L355,800 C350,555 305,480 225,480 Z" fill="#241708" />
        <path d="M225,480 L185,530 L225,700 L265,530 Z" fill="#f0ead9" />
        <path d="M215,540 L235,540 L242,660 L225,690 L208,660 Z" fill="#6e2a12" />
        {/* 脖子 */}
        <rect x="199" y="425" width="52" height="70" rx="20" fill={`url(#${p}-skin-neck)`} />
        {/* 头 */}
        <ellipse cx="225" cy="345" rx="86" ry="103" fill={`url(#${p}-skin)`} />
        <ellipse cx="272" cy="385" rx="30" ry="42" fill="#a86a3e" opacity="0.3" />
        {/* 白发 */}
        <path d="M225,238 C150,238 126,298 135,362 C138,302 160,274 170,274 C160,330 150,382 158,422 C130,382 116,300 149,260 C175,230 205,220 225,220 C245,220 275,230 301,260 C334,300 320,382 292,422 C300,382 290,330 280,274 C290,274 312,302 315,362 C324,298 300,238 225,238 Z" fill="#efe8d8" />
        <path d="M160,300 q-8,60 6,110" stroke="#d9d0bc" strokeWidth="10" fill="none" strokeLinecap="round" />
        {/* 耳 */}
        <ellipse cx="141" cy="352" rx="14" ry="20" fill="#c98d55" />
        <ellipse cx="309" cy="352" rx="14" ry="20" fill="#b87a48" />
        {/* 白眉 */}
        <path d="M170,318 q20,-12 40,-4" stroke="#efe8d8" strokeWidth="8.5" fill="none" strokeLinecap="round" />
        <path d="M240,314 q20,-8 40,4" stroke="#efe8d8" strokeWidth="8.5" fill="none" strokeLinecap="round" />
        {/* 圆框眼镜 */}
        <circle cx="189" cy="346" r="26" fill="rgba(255,244,214,0.16)" stroke="#f7e7b4" strokeWidth="4.5" />
        <circle cx="261" cy="346" r="26" fill="rgba(255,244,214,0.16)" stroke="#f7e7b4" strokeWidth="4.5" />
        <path d="M215,346 h20 M163,341 l-18,-6 M287,341 l18,-6" stroke="#f7e7b4" strokeWidth="4.5" />
        <circle cx="189" cy="348" r="5" fill="#2b1e12" />
        <circle cx="261" cy="348" r="5" fill="#2b1e12" />
        {/* 鼻 */}
        <path d="M225,352 q5,24 -5,37 q7,6 14,2" stroke="#a86a3e" strokeWidth="5" fill="none" strokeLinecap="round" />
        {/* 慈祥微笑 + 法令纹 */}
        <path d="M195,412 q30,22 60,0" stroke="#8f5636" strokeWidth="7" fill="none" strokeLinecap="round" />
        <path d="M188,392 q-6,14 2,26 M262,392 q6,14 -2,26" stroke="#bd8452" strokeWidth="4" fill="none" strokeLinecap="round" />
        {/* 可乐瓶 */}
        <g transform="translate(352,470)" opacity="0.95">
          <path d="M0,0 h18 v14 c10,8 12,20 12,34 v58 c0,10 -8,16 -21,16 c-13,0 -21,-6 -21,-16 v-58 c0,-14 2,-26 12,-34 Z" fill="#b91c1c" transform="translate(-9,0)" />
          <rect x="-6" y="-10" width="12" height="10" rx="3" fill="#f8f8f8" />
        </g>
      </g>
      <text x="30" y="768" fill="#fcd9a0" fontSize="18" fontFamily="Georgia" fontStyle="italic" opacity="0.9">Price is what you pay. Value is what you get.</text>
      <rect width="450" height="800" fill={`url(#${p}-vig)`} />
    </svg>
  );
}

/* ---------------- George Soros · 暗红/黑 · 反身性回环 ---------------- */
function Soros({ className }: P) {
  const p = "s";
  return (
    <svg viewBox="0 0 450 800" className={className} preserveAspectRatio="xMidYMid slice">
      <OilDefs p={p} bg1="#150a08" bg2="#7c2d12" halo="#ff9d7a" />
      <g filter={`url(#${p}-oil)`}>
        <rect width="450" height="800" fill={`url(#${p}-bg)`} />
        <rect width="450" height="800" fill={`url(#${p}-halo)`} />
        {/* 反身性回环（大笔触） */}
        <path d="M95,150 a72,72 0 1,1 60,42" stroke="#c93a2a" strokeWidth="9" fill="none" opacity="0.35" />
        <path d="M355,650 a72,72 0 1,0 -60,-42" stroke="#c93a2a" strokeWidth="9" fill="none" opacity="0.35" />
        {/* 身体 深色西装 */}
        <path d="M225,478 C148,478 103,552 98,800 L352,800 C347,552 302,478 225,478 Z" fill="#141010" />
        <path d="M225,478 L188,528 L225,690 L262,528 Z" fill="#e8e2d6" />
        <path d="M216,536 L234,536 L240,650 L225,678 L210,650 Z" fill="#1c2530" />
        {/* 脖子 */}
        <rect x="200" y="424" width="50" height="68" rx="20" fill={`url(#${p}-skin-neck)`} />
        {/* 头 */}
        <ellipse cx="225" cy="342" rx="84" ry="106" fill={`url(#${p}-skin)`} />
        <ellipse cx="270" cy="382" rx="28" ry="42" fill="#a86a3e" opacity="0.32" />
        {/* 银灰背头 */}
        <path d="M225,234 C158,234 138,288 141,342 C149,286 174,260 225,256 C276,260 301,286 309,342 C312,288 292,234 225,234 Z" fill="#cfc9bf" />
        <path d="M141,342 C137,372 141,402 151,422 C145,386 149,360 155,348 Z" fill="#cfc9bf" />
        <path d="M309,342 C313,372 309,402 299,422 C305,386 301,360 295,348 Z" fill="#cfc9bf" />
        {/* 耳 */}
        <ellipse cx="143" cy="352" rx="13" ry="19" fill="#c98d55" />
        <ellipse cx="307" cy="352" rx="13" ry="19" fill="#b87a48" />
        {/* 灰浓眉 */}
        <path d="M168,316 q22,-13 43,-3" stroke="#a8a196" strokeWidth="8.5" fill="none" strokeLinecap="round" />
        <path d="M239,313 q21,-10 43,3" stroke="#a8a196" strokeWidth="8.5" fill="none" strokeLinecap="round" />
        {/* 锐利眼 */}
        <ellipse cx="189" cy="346" rx="9" ry="6.5" fill="#efe6d6" />
        <ellipse cx="261" cy="346" rx="9" ry="6.5" fill="#efe6d6" />
        <circle cx="189" cy="346" r="4" fill="#180f0a" />
        <circle cx="261" cy="346" r="4" fill="#180f0a" />
        <path d="M176,338 q13,-8 26,-2 M248,336 q13,-6 26,2" stroke="#7a5638" strokeWidth="4" fill="none" strokeLinecap="round" />
        {/* 挺鼻 */}
        <path d="M225,348 q7,28 -6,42 q8,7 16,2" stroke="#a86a3e" strokeWidth="5" fill="none" strokeLinecap="round" />
        {/* 神秘抿笑 */}
        <path d="M200,414 q25,12 50,0" stroke="#8f5636" strokeWidth="6" fill="none" strokeLinecap="round" />
        {/* 量子火焰 */}
        <g transform="translate(62,560)" opacity="0.9">
          <path d="M0,60 C-18,30 -6,12 0,0 C6,12 18,30 0,60 Z" fill="#e88a0b" />
          <path d="M0,52 C-10,32 -3,20 0,12 C3,20 10,32 0,52 Z" fill="#f7d98a" />
        </g>
      </g>
      <text x="26" y="768" fill="#f3b1a0" fontSize="16.5" fontFamily="Georgia" fontStyle="italic" opacity="0.9">How much you make when you're right.</text>
      <rect width="450" height="800" fill={`url(#${p}-vig)`} />
    </svg>
  );
}

/* ---------------- Cathie Wood · 深紫 · 火箭/星辰/方舟 ---------------- */
function Wood({ className }: P) {
  const p = "w";
  return (
    <svg viewBox="0 0 450 800" className={className} preserveAspectRatio="xMidYMid slice">
      <OilDefs p={p} bg1="#241045" bg2="#7e22ce" halo="#e0b3ff" />
      <g filter={`url(#${p}-oil)`}>
        <rect width="450" height="800" fill={`url(#${p}-bg)`} />
        <rect width="450" height="800" fill={`url(#${p}-halo)`} />
        {/* 星辰 */}
        {[[50, 90, 3.5], [400, 70, 3], [375, 230, 3.5], [65, 260, 2.5], [418, 430, 3], [48, 480, 2.5], [392, 705, 3.5], [58, 725, 3]].map(([x, y, r], i) => (
          <circle key={i} cx={x} cy={y} r={r} fill="#f5d0fe" opacity={0.45 + (i % 3) * 0.2} />
        ))}
        {/* 火箭 */}
        <g transform="translate(355,130) rotate(20)">
          <path d="M0,-48 C20,-20 20,20 0,48 C-20,20 -20,-20 0,-48 Z" fill="#efe9fb" />
          <circle cx="0" cy="-8" r="9" fill="#6d28b8" />
          <path d="M-14,26 L-30,52 L-8,42 Z" fill="#b79ae8" />
          <path d="M14,26 L30,52 L8,42 Z" fill="#b79ae8" />
          <path d="M0,48 C8,66 8,84 0,100 C-8,84 -8,66 0,48 Z" fill="#f4a53a" />
        </g>
        {/* 身体 */}
        <path d="M225,478 C150,478 105,552 100,800 L350,800 C345,552 300,478 225,478 Z" fill="#1c0f30" />
        <path d="M225,478 L195,540 L225,700 L255,540 Z" fill="#efe4fa" />
        {/* 脖子 */}
        <rect x="201" y="424" width="48" height="66" rx="20" fill={`url(#${p}-skin-neck)`} />
        {/* 头 */}
        <ellipse cx="225" cy="345" rx="82" ry="100" fill={`url(#${p}-skin)`} />
        <ellipse cx="268" cy="382" rx="26" ry="40" fill="#a86a3e" opacity="0.28" />
        {/* 金色波波头 */}
        <path d="M225,240 C153,240 136,298 141,356 C143,396 149,426 157,446 C149,400 155,380 157,350 C149,380 139,420 127,440 C137,380 126,298 159,260 C184,232 209,224 225,224 C241,224 266,232 291,260 C324,298 313,380 323,440 C311,420 301,380 293,350 C295,380 301,400 293,446 C301,426 307,396 309,356 C314,298 297,240 225,240 Z" fill="#dfb55a" />
        <path d="M158,300 q-6,70 4,130" stroke="#caa144" strokeWidth="8" fill="none" strokeLinecap="round" />
        {/* 耳 */}
        <ellipse cx="145" cy="352" rx="13" ry="19" fill="#c98d55" />
        <ellipse cx="305" cy="352" rx="13" ry="19" fill="#b87a48" />
        {/* 眉 */}
        <path d="M172,320 q20,-11 40,-3" stroke="#8a5c0f" strokeWidth="6.5" fill="none" strokeLinecap="round" />
        <path d="M238,317 q20,-8 40,3" stroke="#8a5c0f" strokeWidth="6.5" fill="none" strokeLinecap="round" />
        {/* 紫框眼镜 */}
        <rect x="162" y="330" width="52" height="36" rx="14" fill="rgba(233,213,255,0.18)" stroke="#e9d5ff" strokeWidth="4.5" />
        <rect x="236" y="330" width="52" height="36" rx="14" fill="rgba(233,213,255,0.18)" stroke="#e9d5ff" strokeWidth="4.5" />
        <path d="M214,346 h22 M162,342 l-16,-6 M288,342 l16,-6" stroke="#e9d5ff" strokeWidth="4.5" />
        <circle cx="188" cy="348" r="5" fill="#241a12" />
        <circle cx="262" cy="348" r="5" fill="#241a12" />
        {/* 鼻 */}
        <path d="M225,352 q5,22 -4,35 q6,6 13,2" stroke="#a86a3e" strokeWidth="5" fill="none" strokeLinecap="round" />
        {/* 自信微笑 */}
        <path d="M200,412 q25,16 50,0" stroke="#8f5636" strokeWidth="6.5" fill="none" strokeLinecap="round" />
        {/* ARK 方舟 */}
        <g transform="translate(70,600)" opacity="0.85" stroke="#eda9fb" strokeWidth="4" fill="none">
          <path d="M0,40 L30,0 L60,40" />
          <path d="M12,40 h36" />
        </g>
      </g>
      <text x="30" y="768" fill="#e9d5ff" fontSize="19" fontFamily="Georgia" fontStyle="italic" opacity="0.9">Invest in the future, today.</text>
      <rect width="450" height="800" fill={`url(#${p}-vig)`} />
    </svg>
  );
}
