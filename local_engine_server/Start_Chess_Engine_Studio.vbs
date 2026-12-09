Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
If fso.FolderExists(baseDir & "\local_engine_server") Then
    serverDir = baseDir & "\local_engine_server"
Else
    serverDir = baseDir
End If

shell.CurrentDirectory = serverDir

' Auto-install websockets silently if missing, then launch GUI without any terminal window
cmd = "cmd /c python -c ""import websockets"" 2>nul || pip install -q websockets"
shell.Run cmd, 0, True
shell.Run "pythonw server.py", 0, False
