
// The following function from OpenAI, ChatGPT, "Can you create a script for just displaying markdown?", 2025-11-02
import { marked } from "marked";

document.addEventListener("DOMContentLoaded", () => {
  const srcNode = document.getElementById("md-source");
  const destNode = document.getElementById("md-content");
  if (!srcNode || !destNode) return;

  const raw = srcNode.textContent || "";
  destNode.innerHTML = marked.parse(raw);
});