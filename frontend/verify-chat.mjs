import assert from "node:assert/strict";
import {renderChat} from "./src/chatMarkdown.ts";

const count = (html, cls) => html.split('class="'+cls+'"').length-1;
const sample = renderChat(String.raw`**时延** $L$、$\tau_{\min}$、\(v=2\times10^8\)。
$$
t_{\mathrm{发送}}=\frac{L}{R}
$$
\[t=\sqrt{a^2+b^2}\]

|类型|结果|
|---|---|
|传播|$d/v$|
`);
assert.equal(count(sample,"chat-inline"),4);
assert.equal(count(sample,"chat-display"),2);
assert.equal(count(sample,"katex-mathml"),6);
assert.match(sample,/<mfrac>/);
assert.match(sample,/<msqrt>/);
assert.match(sample,/<strong>时延<\/strong>/);
assert.match(sample,/<table>/);
assert.equal(count(renderChat(String.raw`$$\begin{aligned}a&=1\\ b&=2\end{aligned}$$`),"katex"),1);
const mixed = renderChat("定价 $10 到 $20，另算 $x_i$ 和 \\$5。\n\n~~~js\nlet a = '$b$';\n~~~\n\n\`$a$\`");
assert.equal(count(mixed,"katex"),1);
assert.match(mixed,/<code>\$a\$<\/code>/);
assert.match(mixed,/\$10 到 \$20/);
assert.match(mixed,/\$b\$/);
const invalid = renderChat(String.raw`错误 $\notARealCommand{<img src=x>}$，正确 $x^2$`);
assert.equal(count(invalid,"math-source"),1);
assert.equal(count(invalid,"katex"),1);
assert.doesNotMatch(invalid,/<img/);
const links = renderChat(String.raw`<script>boom()</script> ![test](https://test.invalid/pixel)
[引用](https://example.org/)
[危险](javascript:alert(1))
$\href{javascript:alert(1)}{x}$
$\includegraphics{https://test.invalid/pixel}$`);
assert.doesNotMatch(links,/<script|<img|href="javascript:/i);
assert.match(links,/href="https:\/\/example.org\//);
console.log("聊天公式、Markdown、代码、金额及不可信内容检查通过");
