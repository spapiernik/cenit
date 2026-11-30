for (const svg of document.querySelectorAll(".result > svg[viewBox]")) {
  const [, , width, height] = svg.getAttribute("viewBox").trim().split(/\s+/);
  svg.setAttribute("width", width);
  svg.setAttribute("height", height);
}
