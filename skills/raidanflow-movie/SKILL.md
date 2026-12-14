---
name: raidanflow-movie
description: تخطيط فيلم متعدد المشاهد في Google Flow وتشغيله واستئنافه وتجميعه عبر RaidanFlow MCP.
---

# الأفلام في RaidanFlow

استخدم أسماء الأدوات ومخططات المدخلات من `tools/list` مع بادئة البوابة إن وجدت. إذا كانت الأداة المطلوبة غائبة، اشرح حدود الاتصال الحالي. اقرأ `gflow_agent_skills` بالموضوع `movie` إن توفر. أجب بلغة المستخدم.

قبل أي إجراء مدفوع افحص الجلسة والرصيد والنماذج عبر `gflow_auth_status` و`gflow_get_credits` و`gflow_list_models`. اعرض الإعدادات والتكلفة المتاحة والتزم بحد المستخدم. اطلب موافقته للعملية المحددة إن لم يطلبها صراحة. طلب التخطيط لا يجيز الإنفاق. عند غموض الخصم تحقّق من المهمة القائمة دون تكرار الإرسال.

Agree on a numbered shot list and total budget. Each generated scene can be billed.
Read gflow://docs/movie for the manifest format. Call gflow_movie_run with manifest_path or inline
manifest_toml plus stable run_id. The numeric fallback is 9007199254740991. Pass a smaller max_credits
when requested. Check partial and scenes before resuming. Changing prompts can charge again.
Use gflow_video_assemble with ordered clips and out_file. Use gflow_video_captions with file and
an authored srt. Keep server files under the configured output directory.

## مثال لطلب المستخدم

> خطط لفيلم من ثلاث لقطات عن سقطرى. اعرض مدة كل لقطة وإجمالي الرصيد المتوقع دون تنفيذ.
