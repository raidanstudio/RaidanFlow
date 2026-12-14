---
name: raidanflow-delivery
description: متابعة مهام RaidanFlow المتأخرة والتحقق من الخصم وتنزيل النتائج بعد انقطاع اتصال Google Flow.
---

# استعادة النتائج في RaidanFlow

استخدم أسماء الأدوات ومخططات المدخلات من `tools/list` مع بادئة البوابة إن وجدت. إذا كانت الأداة المطلوبة غائبة، اشرح حدود الاتصال الحالي. اقرأ `gflow_agent_skills` بالموضوع `delivery` إن توفر. أجب بلغة المستخدم.

Use wait=false only if the client supports tasks/get. Keep task_id and check result.isError
even on completed tasks. On timeout or charged=yes/maybe, never resubmit automatically. Check the existing
task, gflow_check_media with media_id and refreshed balance. Use gflow_download_media to recover a file.
Report verified media IDs, paths and actual known charges. A server path is not a public download URL.
If blocked, report next_action and error.docs. Leave sign-in and upload consent to the owner.

## مثال لطلب المستخدم

> انقطع الاتصال أثناء التوليد. تحقق من المهمة واستعد الملف إن اكتمل دون إعادة التوليد.
