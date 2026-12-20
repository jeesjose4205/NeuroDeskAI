chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (sender.id !== chrome.runtime.id || sender.frameId !== 0 || !sender.tab) return;
  const page = new URL(sender.url);
  const match = /^#nd-([a-f0-9]{48})$/.exec(page.hash);
  if (!match || page.origin !== "https://www.youtube.com" || page.pathname !== "/results") return;
  const ids = message.ids;
  if (!Array.isArray(ids) || !ids.length || ids.length > 2 || !ids.every(id => /^[\w-]{11}$/.test(id))) return;
  fetch("http://127.0.0.1:49371/result/" + match[1], {
    method: "POST", credentials: "omit", redirect: "error",
    body: JSON.stringify({query: page.searchParams.get("search_query"), ids})
  }).then(r => respond(r.ok)).catch(() => respond(false));
  return true;
});
