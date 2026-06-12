; NSIS installer script para Cerys Cert Installer v2 no Windows.
;
; Construir:
;   1. Rodar packaging\build-windows.ps1 (gera dist/Cerys-CertInstaller/)
;   2. Rodar: makensis packaging\installer.nsi
;   3. Saida: dist/Cerys-CertInstaller-Setup.exe
;
; Requer NSIS 3.x instalado (https://nsis.sourceforge.io/Download).

!define APP_NAME       "Cerys Cert Installer"
!define APP_PUBLISHER  "Cerys"
!define APP_URL        "https://www.cerys.com.br/"
!define APP_VERSION    "2.0.0"
!define APP_EXE        "Cerys-CertInstaller.exe"
!define APP_INSTDIR    "$PROGRAMFILES64\Cerys Cert Installer"
!define APP_UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"

Unicode true
SetCompressor /SOLID lzma
ManifestDPIAware true

Name "${APP_NAME}"
OutFile "..\dist\Cerys-CertInstaller-Setup.exe"
InstallDir "${APP_INSTDIR}"
RequestExecutionLevel admin
ShowInstDetails show
ShowUninstDetails show
BrandingText "${APP_PUBLISHER} - ${APP_URL}"

!include "MUI2.nsh"

!define MUI_ICON   "cerys-cert-installer.ico"
!define MUI_UNICON "cerys-cert-installer.ico"
!define MUI_ABORTWARNING

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_LINK "Site oficial"
!define MUI_FINISHPAGE_LINK_LOCATION "${APP_URL}"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_WELCOME
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "PortugueseBR"
!insertmacro MUI_LANGUAGE "English"

Section "Aplicativo principal" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"
  ; Copia toda a pasta gerada pelo PyInstaller (build-windows.ps1 deixa em dist/Cerys-CertInstaller)
  File /r "..\dist\Cerys-CertInstaller\*.*"

  WriteUninstaller "$INSTDIR\uninstall.exe"

  WriteRegStr HKLM "${APP_UNINST_KEY}" "DisplayName"     "${APP_NAME}"
  WriteRegStr HKLM "${APP_UNINST_KEY}" "Publisher"       "${APP_PUBLISHER}"
  WriteRegStr HKLM "${APP_UNINST_KEY}" "URLInfoAbout"    "${APP_URL}"
  WriteRegStr HKLM "${APP_UNINST_KEY}" "DisplayVersion"  "${APP_VERSION}"
  WriteRegStr HKLM "${APP_UNINST_KEY}" "DisplayIcon"     "$INSTDIR\${APP_EXE}"
  WriteRegStr HKLM "${APP_UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "${APP_UNINST_KEY}" "UninstallString" "$INSTDIR\uninstall.exe"
  WriteRegDWORD HKLM "${APP_UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKLM "${APP_UNINST_KEY}" "NoRepair" 1
SectionEnd

Section "Atalho no menu Iniciar" SecStartMenu
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Desinstalar.lnk" "$INSTDIR\uninstall.exe"
SectionEnd

Section "Atalho na area de trabalho" SecDesktop
  CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
SectionEnd

LangString DESC_SecMain      ${LANG_PORTUGUESEBR} "Arquivos do aplicativo (obrigatorio)."
LangString DESC_SecStartMenu ${LANG_PORTUGUESEBR} "Atalhos no menu Iniciar."
LangString DESC_SecDesktop   ${LANG_PORTUGUESEBR} "Atalho na area de trabalho."
LangString DESC_SecMain      ${LANG_ENGLISH}      "Application files (required)."
LangString DESC_SecStartMenu ${LANG_ENGLISH}      "Start menu shortcuts."
LangString DESC_SecDesktop   ${LANG_ENGLISH}      "Desktop shortcut."

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain}      $(DESC_SecMain)
  !insertmacro MUI_DESCRIPTION_TEXT ${SecStartMenu} $(DESC_SecStartMenu)
  !insertmacro MUI_DESCRIPTION_TEXT ${SecDesktop}   $(DESC_SecDesktop)
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  Delete "$INSTDIR\uninstall.exe"
  RMDir /r "$INSTDIR"

  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\Desinstalar.lnk"
  RMDir  "$SMPROGRAMS\${APP_NAME}"
  Delete "$DESKTOP\${APP_NAME}.lnk"

  DeleteRegKey HKLM "${APP_UNINST_KEY}"
SectionEnd
