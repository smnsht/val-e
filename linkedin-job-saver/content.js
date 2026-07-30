(() => {
  const BUTTON_CLASS = "ljs-save-button";
  const LOG = (...args) => console.log("[LinkedIn Job Saver]", ...args);
  LOG("content script loaded on", window.location.href);

  function isVisible(el) {
    const style = getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 1 && rect.height > 1;
  }

  function getJobId() {
    const path = window.location.pathname.match(/\/jobs\/view\/(\d+)/);
    if (path) return path[1];

    const qp = new URLSearchParams(window.location.search).get("currentJobId");
    if (qp) return qp;

    const el = document.querySelector("[data-job-id]");
    if (el) return el.getAttribute("data-job-id");

    return null;
  }

  function getCanonicalUrl(jobId) {
    return jobId
      ? `https://www.linkedin.com/jobs/view/${jobId}/`
      : window.location.href;
  }

  // LinkedIn's job title is not reliably a semantic heading and its CSS classes
  // are hashed/atomic, so the tab title ("Job Title | Company | LinkedIn") is a
  // far more stable source than DOM scraping for these two fields.
  function getTitleAndCompanyFromDocumentTitle() {
    const parts = document.title
      .split("|")
      .map((s) => s.trim())
      .filter(Boolean);
    if (parts.length && /^linkedin$/i.test(parts[parts.length - 1])) parts.pop();
    const title = parts[0] || "";
    const company = parts.length > 1 ? parts.slice(1).join(" | ") : "";
    return { title, company };
  }

  function findSaveButton() {
    // Matches both the "Save" and already-saved "Saved" states of the button.
    const buttons = [...document.querySelectorAll("button")].filter((b) => {
      const aria = (b.getAttribute("aria-label") || "").trim();
      const text = (b.textContent || "").trim();
      return /^saved?\b/i.test(aria) || /^saved?$/i.test(text);
    });
    return buttons.find(isVisible) || buttons[0] || null;
  }

  function getCompanyNameFallback() {
    const link = document.querySelector('a[href*="/company/"]');
    return link && link.textContent.trim() ? link.textContent.trim() : "";
  }

  function findHeadingEl(regex) {
    const candidates = document.querySelectorAll("h1,h2,h3,h4,h5,strong");
    for (const el of candidates) {
      if (regex.test(el.textContent.trim())) return el;
    }
    return null;
  }

  function getTextAfterHeading(regex) {
    const heading = findHeadingEl(regex);
    if (!heading) return "";

    let sib = heading.nextElementSibling;
    while (sib) {
      const t = (sib.innerText || "").trim();
      if (t.length > 20) return t;
      sib = sib.nextElementSibling;
    }
    let parent = heading.parentElement;
    for (let i = 0; i < 4 && parent; i++) {
      const t = (parent.innerText || "").trim();
      if (t.length > 40) return t.replace(heading.textContent.trim(), "").trim();
      parent = parent.parentElement;
    }
    return "";
  }

  // Finds the first text node matching `regex` (optionally only before `boundaryEl`
  // in document order) and climbs a few ancestor levels to pick up sibling spans
  // that make up the full visible line (e.g. "Location · Reposted ... · N applicants").
  function textUpTo(regex, boundaryEl, excludeRegex) {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (
        boundaryEl &&
        boundaryEl.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING
      ) {
        break;
      }
      const text = node.textContent.trim();
      if (!text || !regex.test(text)) continue;

      let el = node.parentElement;
      let best = text;
      for (let i = 0; i < 3 && el; i++) {
        const t = (el.innerText || "").trim().replace(/\s+/g, " ");
        // Stop climbing once the container starts pulling in an unrelated
        // sibling line (e.g. the hirer-status line bleeding into postingInfo).
        if (excludeRegex && excludeRegex.test(t)) break;
        if (t.length >= best.length + 3) best = t;
        el = el.parentElement;
      }
      return best.replace(/·(?=\S)/g, "· ");
    }
    return "";
  }

  function getPostingInfo(boundaryEl) {
    return textUpTo(
      /reposted|\bago\b|\d+\s+applicants?/i,
      boundaryEl,
      /promoted by hirer|actively reviewing|hiring team/i
    );
  }

  function getHirerStatus(boundaryEl) {
    return textUpTo(
      /promoted by hirer|actively reviewing|hiring team/i,
      boundaryEl,
      /reposted|\d+\s+applicants?/i
    );
  }

  // Strips LinkedIn UI chrome that rides along with the description text:
  // the "…more" truncation toggle, and the "Interested in working with us"
  // follow-prompt widget that sits right after the company card.
  function cleanupSectionText(str) {
    return String(str || "")
      .replace(/Interested in working with us in the future\?[\s\S]*$/i, "")
      .replace(/\s*(?:\.\.\.|…)\s*more\s*$/i, "")
      .trim();
  }

  function getAboutJob() {
    return cleanupSectionText(getTextAfterHeading(/^about the job$/i));
  }

  function getAboutCompany() {
    return cleanupSectionText(getTextAfterHeading(/^about the company$/i));
  }

  function escapeXml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function cdata(str) {
    return `<![CDATA[${String(str || "").replace(/]]>/g, "]]]]><![CDATA[>")}]]>`;
  }

  function buildXml(data) {
    return `<?xml version="1.0" encoding="UTF-8"?>
<job>
  <jobId>${escapeXml(data.jobId)}</jobId>
  <url>${escapeXml(data.url)}</url>
  <title>${escapeXml(data.title)}</title>
  <companyName>${escapeXml(data.companyName)}</companyName>
  <postingInfo>${escapeXml(data.postingInfo)}</postingInfo>
  <hirerStatus>${escapeXml(data.hirerStatus)}</hirerStatus>
  <aboutJob>${cdata(data.aboutJob)}</aboutJob>
  <aboutCompany>${cdata(data.aboutCompany)}</aboutCompany>
  <savedAt>${new Date().toISOString()}</savedAt>
</job>
`;
  }

  function resetButton(btn) {
    btn.textContent = "Save to XML";
    btn.classList.remove("ljs-saved", "ljs-error");
  }

  function handleSaveClick(btn) {
    try {
      const jobId = getJobId();
      const { title, company } = getTitleAndCompanyFromDocumentTitle();
      const aboutJobHeading = findHeadingEl(/^about the job$/i);

      const data = {
        jobId: jobId || "",
        url: getCanonicalUrl(jobId),
        title,
        companyName: company || getCompanyNameFallback(),
        postingInfo: getPostingInfo(aboutJobHeading),
        hirerStatus: getHirerStatus(aboutJobHeading),
        aboutJob: getAboutJob(),
        aboutCompany: getAboutCompany()
      };
      LOG("scraped data", data);

      const xml = buildXml(data);
      const filename = `${jobId || "job-" + Date.now()}.xml`;

      chrome.runtime.sendMessage(
        { type: "SAVE_JOB_XML", filename, content: xml },
        (resp) => {
          if (resp && resp.ok) {
            btn.textContent = "Saved ✓";
            btn.classList.add("ljs-saved");
          } else {
            console.error("LinkedIn Job Saver: save failed", resp && resp.error);
            btn.textContent = "Save failed";
            btn.classList.add("ljs-error");
          }
          setTimeout(() => resetButton(btn), 2200);
        }
      );
    } catch (err) {
      console.error("LinkedIn Job Saver: unexpected error", err);
      btn.textContent = "Save failed";
      btn.classList.add("ljs-error");
      setTimeout(() => resetButton(btn), 2200);
    }
  }

  function tryInject() {
    const jobId = getJobId();
    const saveBtn = findSaveButton();
    if (!saveBtn) {
      LOG("no Save button found yet, jobId =", jobId);
      return;
    }

    const existing = document.querySelector(`.${BUTTON_CLASS}`);
    if (existing && existing.dataset.jobId === (jobId || "")) return;
    if (existing) existing.remove();

    LOG("injecting button for jobId =", jobId, "next to Save button:", saveBtn);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = BUTTON_CLASS;
    btn.dataset.jobId = jobId || "";
    btn.textContent = "Save to XML";
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      handleSaveClick(btn);
    });

    const anchor = saveBtn.closest("li") || saveBtn.parentElement || saveBtn;
    anchor.insertAdjacentElement("afterend", btn);
  }

  let scheduled = false;
  const observer = new MutationObserver(() => {
    if (scheduled) return;
    scheduled = true;
    setTimeout(() => {
      scheduled = false;
      tryInject();
    }, 400);
  });
  observer.observe(document.body, { childList: true, subtree: true });

  tryInject();
  let attempts = 0;
  const retry = setInterval(() => {
    tryInject();
    if (++attempts >= 15) clearInterval(retry);
  }, 1500);
})();
