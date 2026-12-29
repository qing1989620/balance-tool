import {memo} from "react";
import {renderChat} from "./chatMarkdown";
import "katex/dist/katex.min.css";
import "./chatText.css";

// Only the display changes. Copies, saved notes and conversation history keep the source.
export const ChatText = memo(function ChatText({text}:{text:string}) {
  return <div className="chat-text" dangerouslySetInnerHTML={{__html:renderChat(text)}}/>;
});
