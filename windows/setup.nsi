Unicode true
!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
Name "RaidanFlow"
OutFile "..\data\winbuild\RaidanFlow-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\RaidanFlow"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 16
VIProductVersion "0.1.0.0"
VIAddVersionKey "ProductName" "RaidanFlow"
VIAddVersionKey "FileDescription" "RaidanFlow Windows x64 Setup"
VIAddVersionKey "FileVersion" "0.1.0"
VIAddVersionKey "LegalCopyright" "RaidanFlow"
Var Paid
Var AutoStart
Var Portal
Var PaidValue
Var AutoValue
Var PortalValue
!define MUI_WELCOMEPAGE_TITLE "تثبيت RaidanFlow"
!define MUI_WELCOMEPAGE_TEXT "استخدم Google Flow من تطبيقات الذكاء الاصطناعي الداعمة لبروتوكول MCP.$\r$\n$\r$\nيحتاج التثبيت إلى الإنترنت. سينزّل Python والمكتبات، وسيستخدم WinGet لتثبيت Chrome وFFmpeg إذا لزم الأمر. قد تظهر مطالبات منفصلة للموافقة على التثبيت.$\r$\n$\r$\nأكمل تسجيل الدخول في متصفح Google فقط ثم أغلق نافذة تسجيل الدخول."
!insertmacro MUI_PAGE_WELCOME
Page custom PreflightPage RequireChecks
Page custom Options SaveOptions
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "تعمل الخدمة محلياً على المنفذ 18763. استخدم اختصارات RaidanFlow في قائمة ابدأ للفحص وإدارة الخدمة وإعداد Cloudflare. تجد رمز الاتصال الخاص في ملف .env داخل مجلد التثبيت. لا تشاركه في المحادثة."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Arabic"

!include "preflight.nsh"
Function .onInit
  StrCpy $INSTDIR "$LOCALAPPDATA\RaidanFlow"
  IfSilent 0 +2
    Abort
  SetShellVarContext current
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP "يتطلب البرنامج Windows 10 أو 11 بنظام x64"
    Abort
  ${EndIf}
  IfFileExists "$INSTDIR\.env" 0 +3
    MessageBox MB_ICONSTOP "يوجد تثبيت سابق. استخدم قائمة ابدأ لإدارة الخدمة أو إعادة تسجيل الدخول. تم الاحتفاظ بملفاتك."
    Abort
  StrCpy $PaidValue 0
  StrCpy $AutoValue 1
  StrCpy $PortalValue 0
FunctionEnd

Function Options
  !insertmacro MUI_HEADER_TEXT "إعداد الاتصال والتشغيل" "سيعمل الخادم على جهازك بحسابك الشخصي"
  nsDialogs::Create 1018
  Pop $0
  ${NSD_CreateLabel} 0 0 100% 22u "الخدمة المحلية   http://127.0.0.1:18763/mcp"
  Pop $0
  ${NSD_CreateCheckbox} 0 23u 100% 16u "تشغيل الخدمة في الخلفية عند تسجيل الدخول إلى Windows"
  Pop $AutoStart
  ${NSD_SetState} $AutoStart $AutoValue
  ${NSD_CreateCheckbox} 0 48u 100% 16u "السماح بتوليد الصور والفيديو بميزانية مفتوحة"
  Pop $Paid
  ${NSD_SetState} $Paid $PaidValue
  ${NSD_CreateLabel} 0 65u 100% 26u "اترك الخيار غير محدد للقراءة فقط. تفعيل التوليد قد يستهلك رصيد Google Flow بالكامل."
  Pop $0
  ${NSD_CreateCheckbox} 0 96u 100% 16u "فتح معالج بوابة Cloudflare بعد التثبيت"
  Pop $Portal
  ${NSD_SetState} $Portal $PortalValue
  ${NSD_CreateLabel} 0 114u 100% 28u "اختياري. يتطلب نطاقاً وهوية Zero Trust وموصّل Cloudflare Tunnel خاصاً على هذا الجهاز."
  Pop $0
  nsDialogs::Show
FunctionEnd

Function SaveOptions
  ${NSD_GetState} $Paid $PaidValue
  ${NSD_GetState} $AutoStart $AutoValue
  ${NSD_GetState} $Portal $PortalValue
  ${If} $PaidValue == 1
    MessageBox MB_YESNO|MB_DEFBUTTON2 "هل توافق على إتاحة توليد مدفوع دون سقف محلي؟" IDYES +2
    Abort
  ${EndIf}
FunctionEnd

!macro Link Name Interpreter Action
  CreateShortcut "$SMPROGRAMS\RaidanFlow\${Name}.lnk" "$INSTDIR\.venv\Scripts\${Interpreter}.exe" '"$INSTDIR\launcher.py" ${Action}'
!macroend

Section "RaidanFlow"
  Call RequireChecks
  SetOutPath "$INSTDIR"
  File "launcher.py"
  File "requirements.lock"
  File "..\data\winbuild\uv.exe"
  File "..\data\winbuild\LICENSE-MIT"
  File "..\data\winbuild\LICENSE-APACHE"
  File "..\README.md"
  SetOutPath "$INSTDIR\assets"
  File "..\assets\raidanflow.png"
  SetOutPath "$INSTDIR\assets\icons"
  File "..\assets\icons\*.svg"
  File "..\assets\icons\LICENSE"
  SetOutPath "$INSTDIR\app"
  File "..\app\__init__.py"
  File "..\app\server.py"
  File "..\app\agent_skills.py"
  SetOutPath "$INSTDIR\scripts"
  File "..\scripts\check-service.py"
  File "..\scripts\setup_cloudflare.py"
  SetOutPath "$INSTDIR\skills"
  File /r "..\skills\SKILL.md"
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\RaidanFlow" "DisplayName" "RaidanFlow"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\RaidanFlow" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  DetailPrint "إعداد Python 3.12"
  nsExec::ExecToLog '"$INSTDIR\uv.exe" venv --no-config --managed-python --allow-existing --python 3.12 "$INSTDIR\.venv"'
  Pop $0
  StrCmp $0 "0" +2
    Goto failed
  DetailPrint "تنزيل المكتبات والتحقق من بصماتها"
  nsExec::ExecToLog '"$INSTDIR\uv.exe" pip install --no-config --python "$INSTDIR\.venv\Scripts\python.exe" --only-binary :all: --require-hashes -r "$INSTDIR\requirements.lock"'
  Pop $0
  StrCmp $0 "0" +2
    Goto failed
  CreateDirectory "$SMPROGRAMS\RaidanFlow"
  !insertmacro Link "Start RaidanFlow" pythonw start
  !insertmacro Link "Stop RaidanFlow" pythonw stop
  !insertmacro Link "Check RaidanFlow" python check
  !insertmacro Link "Google Login" python login
  !insertmacro Link "Cloudflare" python cloudflare
  CreateShortcut "$SMPROGRAMS\RaidanFlow\Files.lnk" "$INSTDIR"
  DetailPrint "تسجيل الدخول وفحص الخدمة"
  ExecWait '"$INSTDIR\.venv\Scripts\python.exe" "$INSTDIR\launcher.py" install $PaidValue' $0
  IfErrors failed
  StrCmp $0 "0" +2
    Goto failed
  ${If} $AutoValue == 1
    CreateShortcut "$SMSTARTUP\RaidanFlow.lnk" "$INSTDIR\.venv\Scripts\pythonw.exe" '"$INSTDIR\launcher.py" start'
  ${EndIf}
  ${If} $PortalValue == 1
    Exec '"$INSTDIR\.venv\Scripts\python.exe" "$INSTDIR\launcher.py" cloudflare'
  ${EndIf}
  Goto done
  failed:
    MessageBox MB_ICONSTOP "لم يكتمل التثبيت. تحقق من الاتصال وWinGet. إذا تم إنشاء ملف الإعدادات استخدم Google Login ثم Check RaidanFlow من قائمة ابدأ."
    Abort
  done:
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  IfFileExists "$INSTDIR\.env" 0 skipstop
  IfFileExists "$INSTDIR\.venv\Scripts\python.exe" 0 skipstop
  ExecWait '"$INSTDIR\.venv\Scripts\python.exe" "$INSTDIR\launcher.py" stop' $0
  StrCmp $0 0 skipstop
  MessageBox MB_ICONSTOP "تعذر إيقاف الخدمة. أغلقها ثم أعد المحاولة."
  Abort
  skipstop:
  Delete "$SMSTARTUP\RaidanFlow.lnk"
  RMDir /r "$SMPROGRAMS\RaidanFlow"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\RaidanFlow"
  RMDir /r "$INSTDIR\.venv"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\scripts"
  RMDir /r "$INSTDIR\skills"
  RMDir /r "$INSTDIR\assets"
  Delete "$INSTDIR\uv.exe"
  Delete "$INSTDIR\launcher.py"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\requirements.lock"
  Delete "$INSTDIR\LICENSE-MIT"
  Delete "$INSTDIR\LICENSE-APACHE"
  Delete "$INSTDIR\Uninstall.exe"
  MessageBox MB_OK "احتُفظ بملفاتك والجلسة والإعدادات في $INSTDIR. انقلها قبل إعادة التثبيت. أزل موارد Cloudflare من حسابك إذا لم تعد تحتاجها."
SectionEnd
