@echo off
setlocal
set "aws=%LOCALAPPDATA%\Programs\Amazon\AWSCLIV2\aws.exe"
if not exist "%aws%" (
  echo AWS CLI was not found in the current Windows profile.
  pause
  exit /b 1
)
echo Sign in to the existing Nirantar project in the AWS browser prompt.
echo Leave this window open until the sign-in completes. No cloud resources will be created.
"%aws%" login --profile nirantar-pilot --region ap-south-1
if errorlevel 1 goto failed
"%aws%" sts get-caller-identity --profile nirantar-pilot --region ap-south-1 --no-cli-pager >nul
if errorlevel 1 goto failed
echo AWS sign-in verified. Return to the chat and say Signed in.
pause
exit /b 0
:failed
echo Sign-in did not complete. Do not share links, tokens or codes.
pause
exit /b 1
