using Microsoft.Toolkit.Uwp.Notifications;
using Microsoft.Win32;
using System.Runtime.InteropServices;
using Windows.Foundation.Metadata;
using Windows.UI.Notifications;
using Windows.UI.Shell;

namespace Pastebound;

internal enum Delivery { RecentOnly, Windows, Opal }

internal sealed record Preferences(
    bool Native = false, bool HideThumbnails = false, bool ReduceMotion = false,
    bool Quiet = false, int TextPercent = 100)
{
    public bool Motion => !ReduceMotion && System.Windows.SystemParameters.ClientAreaAnimation &&
                           !SystemInformation.HighContrast;
    public double Scale {
        get {
            using var accessibility = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Accessibility");
            return Math.Clamp(Math.Max(TextPercent, accessibility?.GetValue("TextScaleFactor") as int? ?? 100),100,225)/100.0;
        }
    }
}

// App-owned banners must opt out whenever the Windows shell would be quiet.
// No polling of other programs' notification content, process titles or keyboard input.
internal static class NotificationPolicy
{
    [DllImport("shell32.dll")] private static extern int SHQueryUserNotificationState(out int value);
    [DllImport("user32.dll")] private static extern nint OpenInputDesktop(uint flags, bool inherit, uint access);
    [DllImport("user32.dll")] private static extern bool CloseDesktop(nint desktop);
    [DllImport("user32.dll")] private static extern bool GetWindowRect(nint hwnd, out Bounds bounds);
    [DllImport("user32.dll")] internal static extern nint GetForegroundWindow();
    [DllImport("user32.dll")] private static extern nint GetShellWindow();
    [StructLayout(LayoutKind.Sequential)] private struct Bounds { public int Left,Top,Right,Bottom; }
    internal static bool Locked { get; set; }
    internal static bool Interactive {
        get {
            if(Locked || !Environment.UserInteractive)return false;
            var input=OpenInputDesktop(0,false,0x0100); // DESKTOP_SWITCHDESKTOP, unavailable on a secure desktop.
            if(input==0)return false;
            CloseDesktop(input);return true;
        }
    }
    internal static Screen Monitor => Screen.FromHandle(GetForegroundWindow());
    private static bool FullScreen()
    {
        var h=GetForegroundWindow();
        if(h!=0 && h==GetShellWindow())return false;
        if(h==0 || !GetWindowRect(h,out var r))return true;
        var screen=Screen.FromHandle(h).Bounds;
        return r.Left<=screen.Left && r.Top<=screen.Top && r.Right>=screen.Right && r.Bottom>=screen.Bottom;
    }
    public static Delivery Choose(Preferences prefs)
    {
        if(prefs.Quiet || !Interactive)return Delivery.RecentOnly;
        try {
            if (SHQueryUserNotificationState(out int state)!=0 || state!=5 || FullScreen())return Delivery.RecentOnly;
            if(ToastNotificationManagerCompat.CreateToastNotifier().Setting!=NotificationSetting.Enabled)
                return Delivery.RecentOnly;
            if(ApiInformation.IsPropertyPresent("Windows.UI.Notifications.ToastNotificationManagerForUser","NotificationMode")){
                if (ToastNotificationManager.GetDefault().NotificationMode!=ToastNotificationMode.Unrestricted)
                    return Delivery.RecentOnly;
            } else return Delivery.Windows; // let the shell evaluate older quiet-hours policies
            if (ApiInformation.IsTypePresent("Windows.UI.Shell.FocusSessionManager") && FocusSessionManager.IsSupported &&
                FocusSessionManager.GetDefault().IsFocusActive)return Delivery.RecentOnly;
            using var push=Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\PushNotifications");
            if(push?.GetValue("ToastEnabled") is 0)return Delivery.RecentOnly;
            var appId=Environment.ProcessPath!.Replace('\\','/');
            using var key=Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Notifications\Settings\"+appId);
            if(key?.GetValue("Enabled") is 0 || key?.GetValue("ShowBanner") is 0)return Delivery.RecentOnly;
            if(prefs.Native || SystemInformation.HighContrast || appId.Length>128)return Delivery.Windows;
            return Delivery.Opal;
        } catch(Exception e) when(e is not OutOfMemoryException) {
            // If a policy query fails we cannot promise preview privacy.
            return Delivery.RecentOnly;
        }
    }
}
