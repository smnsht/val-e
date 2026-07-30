### Install in Edge:

Go to edge://extensions

Enable "Developer mode" (bottom-left toggle)

Click "Load unpacked" → select the linkedin-job-saver folder

Open any LinkedIn job listing — the button appears next to "Save"

Output: each click saves Downloads/LinkedInJobs/<jobId>.xml with jobId, url, title, companyName, postingInfo (the location/reposted/applicants line), hirerStatus (promoted/actively-reviewing line), aboutJob and aboutCompany (as CDATA, full text) — exactly the shape your Gemini scoring prompt needs (job_title, company_name, description text).