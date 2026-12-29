import { useEffect, useState } from "react";
import NewsIndex from "../components/NewsIndex";
import { PortalNav } from "./components/PortalNav";
import { HeroSection } from "./sections/HeroSection";
import { FeaturesSection } from "./sections/FeaturesSection";
import { ProductSection } from "./sections/ProductSection";
import { JourneySection } from "./sections/JourneySection";
import { ShowcaseSection } from "./sections/ShowcaseSection";
import { BoundarySection, PortalFooter } from "./sections/BoundarySection";
import { Spotlights } from "./sections/Spotlights";
import "./landing.css";
import "./interactions.css";

export const PORTAL_CHAPTERS = [
  { id:"hero", label:"首页" },
  { id:"product", label:"平台演示" },
  { id:"journey", label:"信用试算" },
  { id:"showcase", label:"政策文件" },
] as const;
export type PortalChapterId = (typeof PORTAL_CHAPTERS)[number]["id"];
export function portalAppHref(authenticated:boolean) {
  return authenticated ? "/?page=dashboard" : "/?page=login";
}

export default function PortalPage({authenticated}:{authenticated:boolean}){
  const [active,setActive]=useState(0);
  function go(n:number){
    const id=PORTAL_CHAPTERS[n].id;
    history.replaceState(history.state,"",location.pathname+location.search+(n?"#"+id:""));
    const reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.getElementById(id)?.scrollIntoView({behavior:reduced?"instant":"smooth"});
  }
  useEffect(()=>{
    const old=document.title;
    document.title="税无遗策 · 企业财税推演平台";
    const ids=PORTAL_CHAPTERS.map(c=>document.getElementById(c.id));
    const daily=document.querySelector(".portal-page .front-spread");
    const hash=location.hash.slice(1);
    const target=document.getElementById(hash);
    if(target?.closest(".portal-page"))target.scrollIntoView({behavior:"instant"});
    let frame=0;
    function update(){
      if(frame)return;
      frame=requestAnimationFrame(()=>{
        frame=0;
        const next=ids.reduce((n,el,i)=>el&&el.getBoundingClientRect().top<innerHeight*.32?i:n,0);
        setActive(daily && daily.getBoundingClientRect().top < innerHeight*.32 ? -1 : next);
        const top=ids[0]?.getBoundingClientRect().top??0;
        document.querySelector(".portal-navbar")?.classList.toggle("scrolled",top < -40);
      });
    }
    update();
    document.addEventListener("scroll",update,true);
    window.addEventListener("resize",update);
    return ()=>{
      cancelAnimationFrame(frame);
      document.removeEventListener("scroll",update,true);
      window.removeEventListener("resize",update);
      document.title=old;
    }
  },[]);
  return <main className="portal-page" onClick={event=>{
    if(event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const hash=event.target instanceof Element ? event.target.closest('a[href^="#"]')?.getAttribute("href") : null;
    if(!hash)return;
    const target=document.getElementById(hash.slice(1));
    if(!target || !event.currentTarget.contains(target))return;
    event.preventDefault();
    history.pushState(history.state,"",hash);
    target.scrollIntoView({behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});
  }}>
    <PortalNav activeChapter={active} onChapterClick={go} authenticated={authenticated}/>
    <HeroSection authenticated={authenticated} onExplore={()=>go(1)}/>
    <Spotlights/>
    <ProductSection/>
    <FeaturesSection/>
    <JourneySection/>
    <ShowcaseSection/>
    <NewsIndex mode="home"/>
    <BoundarySection/>
    <PortalFooter authenticated={authenticated}/>
  </main>;
}
