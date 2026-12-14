---
name: raidanflow-video
description: إنشاء لقطة فيديو من نص أو صورة أو مراجع، أو تمديد مقطع وتعديله عبر RaidanFlow MCP.
---

# الفيديو في RaidanFlow

استخدم أسماء الأدوات ومخططات المدخلات من `tools/list` مع بادئة البوابة إن وجدت. إذا كانت الأداة المطلوبة غائبة، اشرح حدود الاتصال الحالي. اقرأ `gflow_agent_skills` بالموضوع `video` إن توفر. أجب بلغة المستخدم.

قبل أي إجراء مدفوع افحص الجلسة والرصيد والنماذج عبر `gflow_auth_status` و`gflow_get_credits` و`gflow_list_models`. اعرض الإعدادات والتكلفة المتاحة والتزم بحد المستخدم. اطلب موافقته للعملية المحددة إن لم يطلبها صراحة. طلب التخطيط لا يجيز الإنفاق. عند غموض الخصم تحقّق من المهمة القائمة دون تكرار الإرسال.

Plan a single shot with start state, action, camera movement and end state.
Use gflow_generate_video. Choose t2v for text, i2v with initial_frame and optional end_frame for animation,
or r2v with reference_images or reference_entities for continuity. Keep frames in the same project.
Example arguments {"prompt":"Slow dolly toward a lighthouse as fog clears","mode":"t2v","aspect":"16:9","count":1}
Check duration and resolution against the selected model. For an existing clip use gflow_edit_video
or gflow_extend_video with source and prompt. Use gflow_upscale_video only when requested.

## مثال لطلب المستخدم

> حرّك الصورة المختارة بلقطة رأسية تبتعد فيها الكاميرا ببطء مع الحفاظ على ملامح الموضوع.
