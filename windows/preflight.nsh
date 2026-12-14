; Read-only system checks except for a disposable write probe under LocalAppData.
Var Report
Var RetryBtn
Var Blocked
Var Checks
Var NeedWinget
Var Checked
!define PS "$SYSDIR\WindowsPowerShell\v1.0\powershell.exe"
!macro Append Line
  StrCpy $Checks "$Checks${Line}$\r$\n"
  ${NSD_SetText} $Report "$Checks"
!macroend
!macro Failure Message
  StrCpy $Blocked 1
  !insertmacro Append "تعذّر • ${Message}"
!macroend
Function PreflightPage
  !insertmacro MUI_HEADER_TEXT "فحص متطلبات الجهاز" "لن يبدأ تنزيل البرامج حتى ينجح الفحص وتختار التثبيت."
  nsDialogs::Create 1018
  Pop $0
  ${NSD_CreateLabel} 0 0 100% 116u "جارٍ الفحص…"
  Pop $Report
  ${NSD_CreateButton} 0 119u 100% 18u "إعادة الفحص"
  Pop $RetryBtn
  StrCpy $Checked 0
  ${NSD_OnClick} $RetryBtn RetryChecks
  ${NSD_CreateTimer} RunChecks 200
  nsDialogs::Show
FunctionEnd

Function RetryChecks
  Pop $0
  Call RunChecks
FunctionEnd

Function RunChecks
  ${NSD_KillTimer} RunChecks
  StrCpy $Checked 0
  StrCpy $Blocked 0
  StrCpy $NeedWinget 0
  StrCpy $Checks ""
  EnableWindow $RetryBtn 0
  GetDlgItem $8 $HWNDPARENT 1
  EnableWindow $8 0
  GetDlgItem $9 $HWNDPARENT 3
  EnableWindow $9 0
  !insertmacro Append "النظام • Windows x64   |   Python 3.12 سيُجهّز تلقائياً"
  ${DisableX64FSRedirection}
  nsExec::ExecToStack /TIMEOUT=12000 '"${PS}" -NoLogo -NoProfile -NonInteractive -Command "try { if ([IO.DriveInfo]::new([IO.Path]::GetPathRoot($$env:LOCALAPPDATA)).AvailableFreeSpace -lt 3GB) {exit 2}; $$p=[IO.Path]::Combine($$env:LOCALAPPDATA,[IO.Path]::GetRandomFileName()); $$f=[IO.File]::Open($$p,[IO.FileMode]::CreateNew); $$f.Dispose(); [IO.File]::Delete($$p); exit 0 } catch { exit 1 }"'
  Pop $0
  Pop $1
  ${If} $0 == 0
    !insertmacro Append "التخزين • متاح للكتابة وتتوفر مساحة 3 جيجابايت على الأقل"
  ${ElseIf} $0 == 2
    !insertmacro Failure "وفّر 3 جيجابايت على قرص المستخدم ثم أعد الفحص"
  ${Else}
    !insertmacro Failure "تحقق من PowerShell وصلاحية الكتابة في LocalAppData"
  ${EndIf}
  nsExec::ExecToStack /TIMEOUT=10000 '"${PS}" -NoLogo -NoProfile -NonInteractive -Command "try { $$s=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,18763); $$s.ExclusiveAddressUse=$$true; $$s.Start(); $$s.Stop(); exit 0 } catch { exit 1 }"'
  Pop $0
  Pop $1
  ${If} $0 == 0
    !insertmacro Append "الاتصال المحلي • المنفذ 18763 متاح"
  ${Else}
    !insertmacro Failure "تحقق من المنفذ 18763 وأغلق البرنامج الذي يشغله"
  ${EndIf}
  ${If} ${FileExists} "$PROGRAMFILES64\Google\Chrome\Application\chrome.exe"
  ${OrIf} ${FileExists} "$PROGRAMFILES32\Google\Chrome\Application\chrome.exe"
  ${OrIf} ${FileExists} "$LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
    !insertmacro Append "Google Chrome • مثبت"
  ${Else}
    StrCpy $NeedWinget 1
    !insertmacro Append "Google Chrome • يحتاج إلى تثبيت تلقائي"
  ${EndIf}
  nsExec::ExecToStack /TIMEOUT=8000 '"$SYSDIR\where.exe" ffmpeg.exe'
  Pop $0
  Pop $1
  ${If} $0 == 0
    !insertmacro Append "FFmpeg • مثبت"
  ${Else}
    StrCpy $NeedWinget 1
    !insertmacro Append "FFmpeg • يحتاج إلى تثبيت تلقائي"
  ${EndIf}
  ${If} $NeedWinget == 1
    nsExec::ExecToStack /TIMEOUT=12000 '"$LOCALAPPDATA\Microsoft\WindowsApps\winget.exe" --version'
    Pop $0
    Pop $1
    ${If} $0 == 0
      !insertmacro Append "WinGet • جاهز لتثبيت البرامج الناقصة"
    ${Else}
      !insertmacro Failure "ثبّت App Installer من متجر Microsoft أو ثبّت البرامج الناقصة يدوياً"
    ${EndIf}
  ${EndIf}
  nsExec::ExecToStack /TIMEOUT=26000 '"${PS}" -NoLogo -NoProfile -NonInteractive -Command "foreach ($$h in @($\'pypi.org$\',$\'files.pythonhosted.org$\',$\'github.com$\')) { try { $$c=[Net.Sockets.TcpClient]::new(); if (-not $$c.ConnectAsync($$h,443).Wait(6000)) {exit 1}; $$c.Dispose() } catch {exit 1} }; exit 0"'
  Pop $0
  Pop $1
  ${If} $0 == 0
    !insertmacro Append "الشبكة • يمكن الاتصال بمواقع التنزيل على المنفذ 443"
  ${Else}
    !insertmacro Failure "تحقق من الاتصال بموقعي GitHub وPyPI عبر المنفذ 443"
  ${EndIf}
  ${EnableX64FSRedirection}
  ${If} $Blocked == 0
    StrCpy $Checked 1
    !insertmacro Append "نجح الفحص • اضغط التالي لاختيار الإعدادات"
    EnableWindow $8 1
  ${EndIf}
  EnableWindow $9 1
  EnableWindow $RetryBtn 1
FunctionEnd

Function RequireChecks
  ${If} $Checked != 1
    Abort
  ${EndIf}
FunctionEnd
