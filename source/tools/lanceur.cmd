@echo off
cd /d "%~dp0"
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /codepage:65001 /target:winexe /win32icon:icone.ico /r:System.Windows.Forms.dll "/out:..\Sonic Battle.exe" lanceur.cs
