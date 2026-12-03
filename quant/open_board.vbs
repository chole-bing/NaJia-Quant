Option Explicit
Dim sh, fso, quant, port, edge, i, ok
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
quant = fso.GetParentFolderName(WScript.ScriptFullName)
port = 8877
sh.Run Chr(34) & quant & "\start_board.bat" & Chr(34), 0, True
ok = False
For i = 1 To 20
  If Probe(port) Then
    ok = True
    Exit For
  End If
  WScript.Sleep 500
Next
edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
If Not fso.FileExists(edge) Then edge = "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
If ok Then
  sh.Run Chr(34) & edge & Chr(34) & " --app=http://127.0.0.1:" & port & "/", 1, False
Else
  sh.Run Chr(34) & edge & Chr(34) & " --app=file:///" & Replace(quant, "\", "/") & "/ui/_start_failed.html", 1, False
End If

Function Probe(p)
  On Error Resume Next
  Dim c
  Set c = CreateObject("MSXML2.XMLHTTP")
  c.Open "GET", "http://127.0.0.1:" & p & "/api/meta/health", False
  c.Send
  Probe = (c.Status = 200)
  On Error GoTo 0
End Function
