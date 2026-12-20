using System;
using System.Text;
using System.Linq;
using System.Windows.Automation;
using System.Runtime.InteropServices;
using System.Diagnostics;
using System.Threading;

// One explicit action per invocation. Strings arrive via stdin, never as code.
static class Interaction {
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, IntPtr flag, string data,
        uint options, uint timeout, out IntPtr result);
    [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
    static readonly string[] Editors = {"notepad","winword","code","brave","msedge","chrome","firefox","wordpad"};
    static void Require(bool ok) {
        if (!ok) throw new InvalidOperationException("No safe accessible target. Check focus and try again.");
    }
    static string Read(AutomationElement e) {
        object pattern;
        if (e.TryGetCurrentPattern(TextPattern.Pattern,out pattern))
            return ((TextPattern)pattern).DocumentRange.GetText(64000);
        if (e.TryGetCurrentPattern(ValuePattern.Pattern,out pattern))
            return ((ValuePattern)pattern).Current.Value;
        return null;
    }
    static void Check(IntPtr hwnd, AutomationElement focus) {
        Require(GetForegroundWindow()==hwnd && focus.Equals(AutomationElement.FocusedElement));
        Require(!focus.Current.IsPassword && focus.Current.IsEnabled);
        foreach (int k in new[]{1,2,16,17,18,91,92}) Require(GetAsyncKeyState(k)>=0);
    }
    public static int Run(string[] args) {
        Require(args.Length==3);
        var hwnd = new IntPtr(long.Parse(args[2]));
        Require(hwnd!=IntPtr.Zero && hwnd==GetForegroundWindow());
        var root=AutomationElement.FromHandle(hwnd);
        var focus=AutomationElement.FocusedElement;
        Require(focus!=null && root.Current.ProcessId==focus.Current.ProcessId);
        var process=Process.GetProcessById(root.Current.ProcessId).ProcessName.ToLowerInvariant();
        Require(Editors.Contains(process));
        var title=(root.Current.Name+" "+focus.Current.Name).ToLowerInvariant();
        Require(!new[]{"password","sign in","signin","log in","login","passcode","verification code",
            "checkout","payment","authentication","security code","credit card"}.Any(title.Contains));
        string op=args[1];
        string payload=Encoding.UTF8.GetString(Convert.FromBase64String(Console.ReadLine() ?? ""));
        Check(hwnd,focus);
        if(op=="click") {
            Require(new[]{"save","next","cancel","search","file"}.Contains(payload));
            var elements=root.FindAll(TreeScope.Descendants,
                new PropertyCondition(AutomationElement.NameProperty,payload,PropertyConditionFlags.IgnoreCase))
                .Cast<AutomationElement>().Where(e=>e.Current.IsEnabled && !e.Current.IsOffscreen &&
                    !e.Current.IsPassword && e.Current.ProcessId==root.Current.ProcessId).ToArray();
            if(elements.Length>1) {Console.Write("AMBIGUOUS");return 0;}
            Require(elements.Length==1);
            var target=elements[0];
            Check(hwnd,focus);
            object action;
            if(target.Current.ControlType==ControlType.Edit) target.SetFocus();
            else if(target.TryGetCurrentPattern(InvokePattern.Pattern,out action))
                ((InvokePattern)action).Invoke();
            else if(target.TryGetCurrentPattern(ExpandCollapsePattern.Pattern,out action))
                ((ExpandCollapsePattern)action).Expand();
            else return 3;
            Console.Write("REQUESTED");
            return 0;
        }
        if(op=="keys") {
            Require(new[]{"17,65","17,67","17,86","17,90","17,89","9","27","13","17,83","17,187","17,189","17,36","17,35","8","17,8"}.Contains(payload));
            var keys=payload.Split(',').Select(byte.Parse).ToArray();
            Check(hwnd,focus);
            try {
                foreach(byte k in keys) {
                    Require(GetForegroundWindow()==hwnd);
                    keybd_event(k,0,0,UIntPtr.Zero);
                }
            } finally {
                foreach(byte k in keys.Reverse()) keybd_event(k,0,2,UIntPtr.Zero);
            }
            Console.Write("REQUESTED");
            return 0;
        }
        Require(focus.Current.ControlType==ControlType.Edit || focus.Current.ControlType==ControlType.Document);
        var signature=String.Join(".",focus.GetRuntimeId());
        if(op=="focus") {Console.Write(signature);return 0;}
        Require(op=="type");
        var parts=payload.Split(new[]{'\n'},2);
        Require(parts.Length==2 && parts[0]==signature && parts[1].Length>0 && parts[1].Length<=4000);
        string text=parts[1];
        object pattern;
        string before=Read(focus);
        Require(before!=null && before.Length<64000);
        Check(hwnd,focus);
        string cls=focus.Current.ClassName.ToLowerInvariant();
        if((process=="notepad" || process=="wordpad") && focus.Current.NativeWindowHandle!=0 &&
            (cls=="edit" || cls.StartsWith("richedit"))) {
            if(focus.TryGetCurrentPattern(TextPattern.Pattern,out pattern)) {
                var selection=((TextPattern)pattern).GetSelection();
                Require(!selection.Any(range=>range.GetText(1).Length>0));
            }
            Check(hwnd,focus);
            IntPtr result;
            Require(SendMessageTimeout(new IntPtr(focus.Current.NativeWindowHandle),0x00C2,
                new IntPtr(1),text,2,1200,out result)!=IntPtr.Zero);
        } else {
            Require(focus.TryGetCurrentPattern(ValuePattern.Pattern,out pattern));
            var value=(ValuePattern)pattern;
            Require(!value.Current.IsReadOnly && value.Current.Value==before);
            Check(hwnd,focus);
            value.SetValue(before+text);
        }
        Thread.Sleep(60);
        Check(hwnd,focus);
        string after=Read(focus);
        Console.Write(after!=null && before!=after && after.Replace("\r","").Contains(text.Replace("\r",""))
            ? "VERIFIED" : "UNVERIFIED");
        return 0;
    }
}
