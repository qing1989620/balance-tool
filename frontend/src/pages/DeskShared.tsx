import { ExternalLink, MessageSquareText, Quote } from "lucide-react";

export type Article = {
  id:string; title:string; publisher:string; category:string; summary:string;
  url:string; published:string; collected:string;
};
export type Topic = {
  id:string; title:string; body:string; kind:string; author:string; mine:boolean; created:string;
  helpful:number; replies:number; reactions:string[]; resolved:boolean; source:Article|null;
};
export function localDate(stamp:string) {
  return new Intl.DateTimeFormat("zh-CN",{timeZone:"Asia/Shanghai",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).format(new Date(stamp));
}
export function Original({item}:{item:Article}) {
  return <a className="article-link" href={item.url} target="_blank" rel="noopener noreferrer">{item.title} <ExternalLink size={14}/></a>;
}
export function ReadingTools({item}:{item:Article}) {
  const question = "请结合《"+item.title+"》，说明适用对象、办理前要核实的条件和原文依据。";
  return <div className="reading-tools">
    <a href={item.url} target="_blank" rel="noopener noreferrer"><ExternalLink/>读原文</a>
    <a href={"/?page=qa&ask="+encodeURIComponent(question)}><MessageSquareText/>问政策助手</a>
    <a href={"/?page=forum&source="+item.id}><Quote/>引用到社区</a>
  </div>;
}

export function RiverPrint(){
  // 湘江岸线木刻风格插图，使用可缩放线条。
  const buildings = [[0,45,37],[39,65,25],[66,57,38],[103,79,21],[127,122,29],[158,91,29],[193,62,35],[227,74,18],[250,53,46],[300,45,33],[344,40,34],[380,58,24],[407,70,24],[436,89,21],[460,41,21],[485,65,39],[524,100,20],[548,113,34],[585,76,33],[620,52,29]];
  return <svg className="river-print" viewBox="0 0 640 218" role="img" aria-label="江岸晨光与桥梁，线刻插画">
    <defs>
      <pattern id="hatch" width="4" height="5" patternUnits="userSpaceOnUse"><path d="M0 1H3" stroke="#276456" strokeWidth=".9"/></pattern>
      <pattern id="wood" width="5" height="5" patternUnits="userSpaceOnUse"><path d="M0 5L5 0" stroke="#245c50" strokeWidth=".85"/></pattern>
    </defs>
    <circle cx="365" cy="76" r="57" fill="#da6335"/>
    <g stroke="#fbf8ef" strokeWidth="1.8">{[42,48,87,91,99,103,108,115].map(y=><path key={y} d={`M290 ${y}h149`}/>)}</g>
    <path d="M0 83L97 81L136 70L268 118L316 105L374 121L451 96L492 103L543 74L640 81V170H0Z" fill="#bccec1"/>
    {buildings.map(([x,h,w])=><g key={x} transform={`translate(${x} ${162-h})`} stroke="#155546" strokeWidth="1">
      <rect width={w} height={h} fill="#f7f4e9"/><rect x="2" y="2" width={w*.66} height={h-2} fill="url(#hatch)" stroke="none"/>
      <path d={`M${w*.74} 0h${w*.26}v${h}h-${w*.26}Z`} fill="#295e51"/>
    </g>)}
    <g stroke="#133f36" fill="none">
      <path d="M0 145Q180 140 248 44Q351 165 468 83Q510 132 650 141" strokeWidth="2.5"/>
      {Array.from({length:18},(_,i)=><path key={i} d={`M248 49 L${90+i*17} 153 M468 88 L${364+i*12} 153`} strokeWidth=".85"/>)}
      <path d="M245 175V40h7v135M465 175V77h6v98M0 150H640V158H0" fill="#164e42" strokeWidth="2"/>
      <path d="M0 165H640M0 168H640"/>
    </g>
    {Array.from({length:75},(_,i)=><path key={i} d={`M${(97*i)%645-35} ${172+(i*23)%43}h${15+(i*37)%72}`} stroke={i%6===0?"#cf6c42":"#216353"} strokeWidth={i%4===0?1.8:.9}/>)}
    <path d="M348 187h110l-10 8h-87ZM378 181h54v5h-54ZM395 175h21v5h-21Z" fill="#163f37"/>
    <path d="M24 17q7 -2 12 5q5 -7 12 -5M59 33q4 -2 8 4q5 -5 9 -4M520 18q7 -2 12 5q5 -7 12 -5" fill="none" stroke="#225246" strokeWidth="2"/>
  </svg>
}
