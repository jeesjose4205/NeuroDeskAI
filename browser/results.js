(async () => {
  const initial = location.href;
  if (!/^#nd-[a-f0-9]{48}$/.test(location.hash)) return;
  for (let attempt = 0; attempt < 30 && location.href === initial; attempt++) {
    const ids = [];
    for (const item of document.querySelectorAll("ytd-search ytd-item-section-renderer > #contents > ytd-video-renderer")) {
      if (item.closest("ytd-ad-slot-renderer,ytd-promoted-video-renderer,[is-ad]") ||
          item.querySelector("ytd-ad-badge-renderer,[is-ad]") ||
          /\b(sponsored|promoted)\b/i.test(item.innerText) || !item.getClientRects().length) continue;
      const link = item.querySelector("a#video-title[href^='/watch?']");
      if (!link) continue;
      const url = new URL(link.href);
      const id = url.searchParams.get("v");
      if (url.origin === location.origin && url.pathname === "/watch" && /^[\w-]{11}$/.test(id || "") && !ids.includes(id)) ids.push(id);
      if (ids.length === 2) break;
    }
    if (ids.length === 2 || (attempt >= 15 && ids.length)) {
      await chrome.runtime.sendMessage({ids});
      return;
    }
    await new Promise(resolve => setTimeout(resolve, 400));
  }
})();
