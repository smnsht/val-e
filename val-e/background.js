chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.type !== "SAVE_JOB_XML") return;

  const dataUrl =
    "data:application/xml;charset=utf-8," + encodeURIComponent(message.content);

  chrome.downloads.download(
    {
      url: dataUrl,
      filename: `LinkedInJobs/${message.filename}`,
      conflictAction: "overwrite",
      saveAs: false
    },
    (downloadId) => {
      if (chrome.runtime.lastError) {
        sendResponse({ ok: false, error: chrome.runtime.lastError.message });
      } else {
        sendResponse({ ok: true, downloadId });
      }
    }
  );

  return true; // keep the message channel open for the async sendResponse
});
