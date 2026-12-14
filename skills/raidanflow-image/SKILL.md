---
name: raidanflow-image
description: توليد الصور وتعديلها بالمراجع ورفع الدقة وفصل الطبقات في Google Flow عبر RaidanFlow MCP.
---

# الصور في RaidanFlow

استخدم أسماء الأدوات ومخططات المدخلات من `tools/list` مع بادئة البوابة إن وجدت. إذا كانت الأداة المطلوبة غائبة، اشرح حدود الاتصال الحالي. اقرأ `gflow_agent_skills` بالموضوع `image` إن توفر. أجب بلغة المستخدم.

قبل أي إجراء مدفوع افحص الجلسة والرصيد والنماذج عبر `gflow_auth_status` و`gflow_get_credits` و`gflow_list_models`. اعرض الإعدادات والتكلفة المتاحة والتزم بحد المستخدم. اطلب موافقته للعملية المحددة إن لم يطلبها صراحة. طلب التخطيط لا يجيز الإنفاق. عند غموض الخصم تحقّق من المهمة القائمة دون تكرار الإرسال.

Compose a prompt with subject, framing, light, palette, style and exact visible text.
Use gflow_generate_image with count=1 unless more requested. Example arguments
{"prompt":"A terracotta vase in soft window light","aspect":"1:1","count":1}
Keep project and media_id for continuity. Use reference_images for variations, gflow_upscale_image for
size, gflow_decompose_image_layers for separation or gflow_generate_svg_layers for vector layers.

## مثال لطلب المستخدم

> صمّم صورة مربعة لفنجان قهوة يمني بإضاءة صباحية. اعرض الوصف والتكلفة قبل التوليد.
