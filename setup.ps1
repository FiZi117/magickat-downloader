# The popup of setup.bat, and with -Remove the one of uninstall.bat. Double-click those, not this file.
# It uses only what every Windows has. If it can't open, the .bat files ask their questions in the black window.
# It runs twice: once in the black window, which closes as soon as the popup is there, and once without one, for the popup.
# The .bat files hear 11 when the popup is there, and anything else when it didn't work.
# The popup itself ends with 10 for done and 11 for cancelled.
# -Tell is the file with which the popup says that it is there.
# -Quiet, -Pick and -Other are for the tests: no window, what would have been ticked, and if there is another copy.
param([switch]$Remove, [switch]$Quiet, [string]$Pick = '', [switch]$Other, [string]$Tell = '')
$ErrorActionPreference = 'Stop'
$windows = [Environment]::OSVersion.Platform -eq 'Win32NT'
$here = $PSScriptRoot
$private = Join-Path $here 'App data'
$before = Join-Path $env:LOCALAPPDATA 'MagickatDownloader'  # before 1.0, and then for all copies of the app together
$note = Join-Path $private 'setup.json'  # which programs setup added, so that uninstall knows
$logs = [IO.Path]::GetTempPath()
$yes = [string][char]0x2713; $no = [string][char]0x2013; $dots = [string][char]0x2026

if (-not $Quiet -and -not $Tell) {
    $Tell = Join-Path $logs "magickat-window-$PID.txt"
    Remove-Item -LiteralPath $Tell -ErrorAction SilentlyContinue
    $start = New-Object Diagnostics.ProcessStartInfo
    $start.FileName = (Get-Process -Id $PID).Path
    $start.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Tell `"$Tell`"$(if ($Remove) { ' -Remove' })"
    $start.UseShellExecute = $false; $start.CreateNoWindow = $true
    $popup = [Diagnostics.Process]::Start($start)
    while (-not (Test-Path -LiteralPath $Tell) -and -not $popup.HasExited) { Start-Sleep -Milliseconds 100 }
    $there = (Test-Path -LiteralPath $Tell) -or $popup.ExitCode -in 10, 11
    Remove-Item -LiteralPath $Tell -ErrorAction SilentlyContinue
    exit $(if ($there) { 11 } else { 1 })
}

$programs = @(
    @{ Name = 'Python'; Id = 'Python.Python.3.13'; What = 'runs the app' }
    @{ Name = 'FFmpeg'; Id = 'yt-dlp.FFmpeg'; What = 'joins picture and sound' }
    @{ Name = 'Deno'; Id = 'DenoLand.Deno'; What = 'helps with YouTube' }
    @{ Name = 'WebView2'; Id = 'Microsoft.EdgeWebView2Runtime'; What = 'shows the window' }
)

# ---- what is on this PC ----

# Windows' own list of folders with programs. A program that was just installed is on it, but not yet in our copy.
function Update-Path {
    if (-not $windows) { return }
    $all = @($env:Path -split ';') + ([Environment]::GetEnvironmentVariable('Path', 'Machine') -split ';') + ([Environment]::GetEnvironmentVariable('Path', 'User') -split ';')
    $env:Path = ($all | Where-Object { $_ } | Select-Object -Unique) -join ';'
}

function Test-Command($name) { [bool](Get-Command $name -CommandType Application -ErrorAction SilentlyContinue) }

function Start-Quietly($file, $arguments) {
    $out = Join-Path $logs 'magickat-setup.txt'; $bad = Join-Path $logs 'magickat-setup-errors.txt'
    $process = Start-Process -FilePath $file -ArgumentList $arguments -WorkingDirectory $here -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError $bad
    $null = $process.Handle  # without this, Windows forgets how it ended
    $process
}

function Test-Run($file, $arguments) {
    try { $process = Start-Quietly $file $arguments; $process.WaitForExit(); $process.ExitCode -eq 0 } catch { $false }
}

function Test-Program($name) {
    switch ($name) {
        'Python' { return (Test-Command 'py') -and (Test-Run 'py' '-3 -c "import sys; sys.exit(sys.version_info < (3, 11))"') }  # yt-dlp needs 3.11
        'WebView2' {
            foreach ($root in 'HKLM:\SOFTWARE\WOW6432Node', 'HKLM:\SOFTWARE', 'HKCU:\Software') {
                $key = "$root\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
                try { if ((Get-ItemProperty -LiteralPath $key).pv -match '[1-9]') { return $true } } catch { }
            }
            return $false
        }
        default { return Test-Command $name.ToLower() }
    }
}

function Test-AppOpen {
    foreach ($folder in @($private) + @(if (-not $script:elsewhere) { $before })) {
        $inside = $folder + [IO.Path]::DirectorySeparatorChar
        if (Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith($inside, 'OrdinalIgnoreCase') }) { return $true }
    }
    $false
}

# Does the Desktop shortcut open another copy of the app? Then the shortcut and the old folder are not ours to remove.
function Test-OtherCopy {
    if ($Quiet) { return [bool]$Other }
    try {
        $link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Magickat Downloader.lnk'
        if (-not (Test-Path -LiteralPath $link)) { return $true }  # can't tell, so be careful
        $at = (New-Object -ComObject WScript.Shell).CreateShortcut($link).WorkingDirectory
        if (-not $at -or $at.Contains('?')) { return $true }  # it can't read every letter
        ($at.TrimEnd('\') -ne $here.TrimEnd('\')) -and (Test-Path -LiteralPath (Join-Path $at 'app.py'))
    } catch { $true }
}

function Remove-Before {
    if ($script:elsewhere -or -not (Test-Path -LiteralPath $before)) { return }
    try { Remove-Item -LiteralPath $before -Recurse -Force } catch { }  # it only takes up room
}

function Add-LineAboutBefore {
    if (Test-Path -LiteralPath $before) { Add-Line "Older versions kept their parts in $before. Delete that folder if you have no other copy of the app." }
}

function Read-Note {
    foreach ($file in $note, (Join-Path $before 'setup.json')) {
        try { return , @((Get-Content -LiteralPath $file -Raw | ConvertFrom-Json).added) } catch { }
    }
    $null  # the comma keeps an empty list a list
}

# ---- the window ----

$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Width="450" Height="470" ResizeMode="CanMinimize" WindowStartupLocation="CenterScreen" Background="White" FontFamily="Segoe UI" FontSize="14" Foreground="#1C2430">
  <Window.Resources>
    <Style TargetType="Button">
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Edge" CornerRadius="5" BorderThickness="1" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="Edge" Property="Opacity" Value="0.85"/></Trigger>
              <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="Edge" Property="BorderBrush" Value="#1C2430"/></Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>
  <DockPanel>
    <Border DockPanel.Dock="Bottom" Background="#F3F5F8" BorderBrush="#E3E7EC" BorderThickness="0,1,0,0" Padding="22,12">
      <StackPanel Orientation="Horizontal" HorizontalAlignment="Right">
        <Button x:Name="Second" MinWidth="88" Height="31" Padding="16,0" Background="White" BorderBrush="#B9C2CE"/>
        <Button x:Name="First" MinWidth="88" Height="31" Padding="16,0" Margin="9,0,0,0" Foreground="White" Background="#2F7DE0" BorderBrush="#2F7DE0"/>
      </StackPanel>
    </Border>
    <StackPanel DockPanel.Dock="Top" Orientation="Horizontal" Margin="22,18,22,12">
      <Image x:Name="Cat" Width="46" Height="46" Margin="0,0,13,0"/>
      <StackPanel VerticalAlignment="Center" Width="330">
        <TextBlock x:Name="Head" FontSize="18" FontWeight="SemiBold" TextWrapping="Wrap"/>
        <TextBlock x:Name="Under" FontSize="13" Foreground="#5A6675" TextWrapping="Wrap"/>
      </StackPanel>
    </StackPanel>
    <ScrollViewer VerticalScrollBarVisibility="Auto"><StackPanel x:Name="Body" Margin="22,0"/></ScrollViewer>
  </DockPanel>
</Window>
'@

function New-Text($text, $color = '#5A6675', $size = 13) {
    $block = New-Object Windows.Controls.TextBlock
    $block.Text = $text; $block.Foreground = $color; $block.FontSize = $size; $block.TextWrapping = 'Wrap'
    $block
}

function Add-Line($text) {
    if ($Quiet) { "  $text"; return }
    $block = New-Text $text; $block.Margin = '0,10,0,0'; $null = $ui.Body.Children.Add($block)
}

function Add-Row($mark, $name, $what, $state) {
    if ($Quiet) { "  $mark $name | $what | $state"; return }
    $grid = New-Object Windows.Controls.Grid; $grid.Margin = '0,5'
    $cells = (New-Text $mark), (New-Text $name '#1C2430' 14), (New-Text $what), (New-Text $state '#5A6675' 12)
    $cells[0].Foreground = $(if ($mark -eq $yes) { '#1C7A12' } elseif ($mark -eq '!') { '#C0392B' } else { '#2F7DE0' })
    $cells[0].FontWeight = 'Bold'; $cells[1].FontWeight = 'SemiBold'
    $at = 0
    foreach ($width in '24', '84', '*', 'Auto') {
        $column = New-Object Windows.Controls.ColumnDefinition; $column.Width = $width; $grid.ColumnDefinitions.Add($column)
        [Windows.Controls.Grid]::SetColumn($cells[$at], $at); $null = $grid.Children.Add($cells[$at]); $at++
    }
    $null = $ui.Body.Children.Add($grid)
}

function Add-Box($key, $name, $what, $ticked) {
    $script:ticks[$key] = $ticked
    if ($Quiet) { "  [$(if ($ticked) { 'x' } else { ' ' })] $name | $what"; return }
    $words = New-Object Windows.Controls.StackPanel
    $null = $words.Children.Add((New-Text $name '#1C2430' 14)); $null = $words.Children.Add((New-Text $what '#5A6675' 12))
    $box = New-Object Windows.Controls.CheckBox
    $box.Content = $words; $box.IsChecked = $ticked; $box.Tag = $key; $box.Margin = '0,5'; $box.VerticalContentAlignment = 'Top'
    $box.Add_Click({ $script:ticks[$this.Tag] = [bool]$this.IsChecked })
    $null = $ui.Body.Children.Add($box)
}

# Empties the window and names the buttons. A button without a name isn't there.
function Show-Page($head, $under, $first, $onFirst, $second = '', $onSecond = { Close-Window }) {
    $script:onFirst = $onFirst; $script:onSecond = $onSecond
    if ($Quiet) { "[$head] $under"; return }
    $ui.Body.Children.Clear(); $ui.Head.Text = $head; $ui.Under.Text = $under
    foreach ($pair in ($ui.First, $first), ($ui.Second, $second)) {
        $pair[0].Content = $pair[1]; $pair[0].Visibility = $(if ($pair[1]) { 'Visible' } else { 'Collapsed' })
    }
}

function Close-Window { if (-not $Quiet) { $ui.Window.Close() } }

# ---- doing it, one step after the other ----

# Every step: Row (which line it belongs to), File and Text (what to run), or Do (something of our own).
function Step-Forward {
    if ($script:running) {
        if (-not $script:running.HasExited) { return }
        $good = $script:running.ExitCode -eq 0; $script:running = $null
        Complete-Step $good
        return
    }
    if (-not $script:steps.Count) { Stop-Clock; & $script:whenDone; return }
    $step = $script:steps[0]
    if ($rows[$step.Row].State -ne 'working') { $rows[$step.Row].State = 'working'; Show-Rows }
    if ($step.Need -and $rows[$step.Need].State -eq 'failed') { Complete-Step $false; return }
    try {
        if ($step.Do) { & $step.Do; Complete-Step $true; return }
        $script:running = Start-Quietly (& $step.File) $step.Text
    } catch { Complete-Step $false }
}

function Complete-Step($good) {
    $step = $script:steps[0]; $script:steps.RemoveAt(0)
    if ($step.Check) { Update-Path; $good = $good -or (& $step.Check) }
    $row = $rows[$step.Row]
    if (-not $good) {
        $row.State = 'failed'
        while ($script:steps.Count -and $script:steps[0].Row -eq $step.Row) { $script:steps.RemoveAt(0) }
    } elseif (-not ($script:steps.Count -and $script:steps[0].Row -eq $step.Row)) { $row.State = 'ready' }
    Show-Rows
}

function Show-Rows {
    if ($Quiet) { return }
    $ui.Body.Children.Clear()
    foreach ($row in $rows.Values) {
        $mark = switch ($row.State) { 'here' { $yes } 'ready' { $yes } 'working' { $dots } 'failed' { '!' } default { '' } }
        Add-Row $mark $row.Name '' $words[$row.State]
    }
    $done = @($rows.Values | Where-Object { $_.State -in 'here', 'ready', 'failed' }).Count
    $bar = New-Object Windows.Controls.ProgressBar
    $bar.Height = 7; $bar.Maximum = $rows.Count; $bar.Value = $done; $bar.Margin = '0,14,0,0'
    $null = $ui.Body.Children.Add($bar)
}

function Start-Steps($whenDone) {
    $script:whenDone = $whenDone; $script:running = $null; $script:busy = $true
    Show-Rows
    if ($Quiet) { while ($script:busy) { Step-Forward; Start-Sleep -Milliseconds 20 }; return }
    $script:clock = New-Object Windows.Threading.DispatcherTimer
    $clock.Interval = [TimeSpan]::FromMilliseconds(200); $clock.Add_Tick({ Step-Forward }); $clock.Start()
}

function Stop-Clock { $script:busy = $false; if ($script:clock) { $script:clock.Stop() } }

# Cancel, or the X, while something is being installed.
function Stop-Steps {
    Stop-Clock
    if ($script:running -and -not $script:running.HasExited) { & taskkill.exe /T /F /PID $script:running.Id 2>&1 | Out-Null }
    $script:steps.Clear()
}

# ---- setup ----

function Get-Python { if (Test-Command 'py') { 'py' } else { throw 'no Python' } }

function Save-Note {
    $known = Read-Note
    if ($again -and $null -eq $known) { return }  # set up before there was a note: nobody knows any more
    $added = @($known) + @($rows.Values | Where-Object { $_.Id -and $_.State -eq 'ready' } | ForEach-Object { $_.Name })
    $null = New-Item -ItemType Directory -Force -Path $private
    @{ added = @($added | Where-Object { $_ } | Select-Object -Unique) } | ConvertTo-Json | Set-Content -LiteralPath $note -Encoding ASCII
}

function Show-Setup {
    Update-Path
    $script:rows = [ordered]@{}
    foreach ($program in $programs) {
        $rows[$program.Name] = @{ Name = $program.Name; Id = $program.Id; What = $program.What; State = $(if (Test-Program $program.Name) { 'here' } else { 'wanted' }) }
    }
    $script:again = (Test-Path -LiteralPath (Join-Path $private 'venv')) -or (Test-Path -LiteralPath (Join-Path $before 'venv'))
    $script:elsewhere = Test-OtherCopy
    $rows['App data'] = @{ Name = 'App data'; What = "the app's own parts"; State = 'wanted' }
    $rows['Shortcuts'] = @{ Name = 'Shortcuts'; What = 'Desktop and this folder'; State = 'wanted' }
    Show-Page 'Set up Magickat Downloader?' 'Nothing is installed until you click Install.' 'Install' { Start-Setup } 'Cancel'
    foreach ($row in $rows.Values) {
        if ($row.State -eq 'here') { Add-Row $yes $row.Name $row.What 'already here' }
        else { Add-Row '+' $row.Name $row.What $(if ($again -and -not $row.Id) { 'will be renewed' } else { 'will be added' }) }
    }
    Add-Line "Windows may ask for permission for some of them. With Install you also accept the programs' own terms."
    if ($env:OneDrive -and $here.StartsWith($env:OneDrive, 'OrdinalIgnoreCase') -and (Get-Process OneDrive -ErrorAction SilentlyContinue)) {
        Add-Line 'This folder is inside OneDrive, which will upload the app too. A folder such as C:\Magickat works better.'
    }
    if ($here.Length -gt 100) { Add-Line 'The path of this folder is very long, which can go wrong. A folder such as C:\Magickat works better.' }
}

function Start-Setup {
    if (Test-AppOpen) {
        Show-Page 'Magickat Downloader is open' 'Close it first, then click Try again.' 'Try again' { Start-Setup } 'Cancel'
        return
    }
    $script:result = 10
    $script:words = @{ here = 'already here'; wanted = 'waiting'; working = "installing$dots"; ready = 'added'; failed = "didn't work" }
    $script:steps = New-Object Collections.ArrayList
    foreach ($row in @($rows.Values | Where-Object { $_.Id -and $_.State -ne 'here' })) {
        $name = $row.Name
        $null = $steps.Add(@{ Row = $name; File = { 'winget' }; Text = "install --id $($row.Id) -e --silent --accept-source-agreements --accept-package-agreements"; Check = { Test-Program $name }.GetNewClosure() })
    }
    $python = Join-Path $private 'venv\Scripts\python.exe'
    if (-not $windows) { $python = Join-Path $private 'venv/bin/python' }
    $null = $steps.Add(@{ Row = 'App data'; Need = 'Python'; Do = {
        # Forget a half-finished update, so it can't undo the files you have now.
        foreach ($folder in $private, $before) { Get-ChildItem -LiteralPath $folder -Filter 'update-*' -Directory -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force } } })
    # --clear starts from an empty folder, so running setup again also repairs broken packages.
    $null = $steps.Add(@{ Row = 'App data'; File = { Get-Python }; Text = "-3 -m venv --clear `"$(Join-Path $private 'venv')`"" })
    $null = $steps.Add(@{ Row = 'App data'; File = { $python }.GetNewClosure(); Text = '-m pip install -U pip -r requirements.txt' })
    $null = $steps.Add(@{ Row = 'Shortcuts'; Need = 'App data'; File = { $python }.GetNewClosure(); Text = 'shortcut.py' })
    Show-Page "Setting up$dots" 'This can take a few minutes.' '' {} 'Cancel' { Stop-Setup }
    Start-Steps { Save-Note; Remove-OldApp; Show-SetupDone }
}

function Stop-Setup {
    Stop-Steps; Save-Note
    Show-Page 'Setup was stopped' 'The app is not ready yet.' 'Close' { Close-Window }
    Add-Line 'What was already added stays. Run setup.bat again to finish, or uninstall.bat to remove it.'
}

# Before 0.18 the app was called YouTube Downloader. Its private folder goes to the Recycle Bin.
function Remove-OldApp {
    if (-not $windows) { return }
    try {
        $link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'YouTube Downloader.lnk'
        if ((Test-Path -LiteralPath $link) -and ((New-Object -ComObject WScript.Shell).CreateShortcut($link).TargetPath -like '*\YouTubeDownloader\venv\*')) { Remove-Item -LiteralPath $link }
        $old = Join-Path $env:LOCALAPPDATA 'YouTubeDownloader'
        if (Test-Path -LiteralPath "$old\venv\Scripts\pythonw.exe") {
            Add-Type -AssemblyName Microsoft.VisualBasic
            [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("$old\venv", 'OnlyErrorDialogs', 'SendToRecycleBin')
            if (-not (Get-ChildItem -LiteralPath $old -Force)) { Remove-Item -LiteralPath $old }
        }
    } catch { }  # it only takes up room
}

function Show-SetupDone {
    $failed = @($rows.Values | Where-Object { $_.State -eq 'failed' })
    if (-not $failed) {
        Show-Page 'All done' 'Magickat Downloader is on your Desktop.' 'Open Magickat' { Open-App; Close-Window } 'Close'
        Add-Line 'Keep this folder where it is. If you move it, run setup.bat again.'
        Add-Line 'To remove the app later, use uninstall.bat in this folder.'
        Remove-Before; Add-LineAboutBefore
        return
    }
    Show-Page "Something couldn't be installed" 'The app needs it. Check your internet, then try again.' 'Try again' { Show-Setup } 'Close'
    foreach ($row in $failed) { Add-Row '!' $row.Name $row.What "didn't work" }
    Add-Line "If that doesn't help, install it yourself. Python: python.org, FFmpeg: ffmpeg.org, Deno: deno.com, WebView2: search for `"WebView2 Runtime`" on microsoft.com. Then run setup.bat again."
}

function Open-App { Start-Process -FilePath (Join-Path $here 'Magickat Downloader.lnk') }

# ---- uninstall ----

function Show-Remove {
    Update-Path
    $added = Read-Note
    $script:elsewhere = Test-OtherCopy
    $script:offered = @($programs | Where-Object { $_.Name -ne 'WebView2' -and ($null -eq $added -or $added -contains $_.Name) -and (Test-Program $_.Name) })
    $script:ticks = @{}
    Show-Page 'Remove Magickat Downloader?' 'Your downloaded videos and music are always kept.' 'Remove' { Start-Remove } 'Cancel'
    Add-Box 'Settings' 'Settings and history' 'also the achievements and the list' $true
    if ($offered) {
        Add-Line $(if ($null -eq $added) { 'Extra programs the app uses:' } else { 'Extra programs that setup added:' })
        foreach ($program in $offered) { Add-Box $program.Name $program.Name $program.What $false }
        Add-Line 'Tick these only if nothing else on your PC uses them.'
    }
}

function Start-Remove {
    if (Test-AppOpen) {
        Show-Page 'Magickat Downloader is open' 'Close it first, then click Try again.' 'Try again' { Start-Remove } 'Cancel'
        return
    }
    $script:result = 10
    $script:words = @{ wanted = 'waiting'; working = "removing$dots"; ready = 'removed'; failed = "couldn't be removed" }
    $script:rows = [ordered]@{ 'The app' = @{ Name = 'The app'; State = 'wanted' } }
    $script:steps = New-Object Collections.ArrayList
    $null = $steps.Add(@{ Row = 'The app'; Do = { Remove-AppFiles } })
    if ($ticks['Settings']) {
        $rows['Settings'] = @{ Name = 'Settings'; State = 'wanted' }
        $null = $steps.Add(@{ Row = 'Settings'; Do = { Remove-Settings } })
    }
    foreach ($program in @($offered | Where-Object { $ticks[$_.Name] })) {
        $rows[$program.Name] = @{ Name = $program.Name; State = 'wanted' }
        $null = $steps.Add(@{ Row = $program.Name; File = { 'winget' }; Text = "uninstall --id $($program.Id) -e --silent --accept-source-agreements" })
    }
    Show-Page "Removing$dots" 'This takes a moment.' '' {} ''
    Start-Steps { Show-RemoveDone }
}

# Only the app's own files. Anything else in this folder is kept. uninstall.bat goes last, see Remove-Last.
function Remove-AppFiles {
    if (Test-Path -LiteralPath $private) { Remove-Item -LiteralPath $private -Recurse -Force }
    Remove-Before
    foreach ($folder in @($here) + @(if (-not $script:elsewhere) { [Environment]::GetFolderPath('Desktop') })) {
        if ($folder) { Remove-Item -LiteralPath (Join-Path $folder 'Magickat Downloader.lnk') -ErrorAction SilentlyContinue }
    }
    $list = Join-Path $here 'manifest.json'
    $files = (Get-Content -LiteralPath $list -Raw | ConvertFrom-Json).files.PSObject.Properties.Name
    foreach ($file in $files) {
        if ($file -eq 'uninstall.bat' -or $file -match '\.\.|:') { continue }
        $path = Join-Path $here $file
        Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
        $folder = Split-Path $path
        while ($folder -ne $here -and (Test-Path -LiteralPath $folder) -and -not (Get-ChildItem -LiteralPath $folder -Force)) { Remove-Item -LiteralPath $folder; $folder = Split-Path $folder }
    }
    Remove-Item -LiteralPath $list
}

# When the app is gone and the popup is closed: uninstall.bat, and this folder if nothing else is in it.
function Remove-Last {
    if (-not $Remove -or $script:result -ne 10) { return }
    try {
        Set-Location -LiteralPath $logs; [Environment]::CurrentDirectory = $logs  # Windows keeps a folder that a program is in
        Remove-Item -LiteralPath (Join-Path $here 'uninstall.bat')
        if (-not (Get-ChildItem -LiteralPath $here -Force)) { Remove-Item -LiteralPath $here }
    } catch { }  # then an empty folder or one small file stays
}

function Remove-Settings {
    foreach ($name in 'settings.json', 'queue.json', 'history.json') { Remove-Item -LiteralPath (Join-Path $here $name) -ErrorAction SilentlyContinue }
}

function Show-RemoveDone {
    if ($rows['The app'].State -eq 'failed') {
        $script:result = 11  # uninstall.bat stays, to try again
        Show-Page "The app couldn't be removed" 'Your downloads are still where you saved them.' 'Close' { Close-Window }
    } else { Show-Page 'Magickat Downloader is gone' 'Your downloads are still where you saved them.' 'Close' { Close-Window } }
    foreach ($row in $rows.Values) { if ($row.State -eq 'failed') { Add-Row '!' $row.Name '' $words.failed } else { Add-Row $yes $row.Name '' 'removed' } }
    if (-not $ticks['Settings']) { Add-Row $no 'Settings' '' 'kept' }
    foreach ($program in $offered) { if (-not $ticks[$program.Name]) { Add-Row $no $program.Name '' 'kept' } }
    if (@($rows.Values | Where-Object { $_.State -eq 'failed' })) {
        Add-Line 'Programs can be removed in Windows Settings > Apps.'
    }
    Add-LineAboutBefore
}

# ---- go ----

$script:result = 11; $script:busy = $false; $script:clock = $null; $script:running = $null; $script:ticks = @{}; $script:elsewhere = $true
if ($Quiet) {
    if ($Remove) {
        Show-Remove
        foreach ($key in @($ticks.Keys)) { $ticks[$key] = ($Pick -split ',') -contains $key }
    } else { Show-Setup }
    if ($Pick -ne 'cancel') { & $onFirst }
    Remove-Last
    exit $script:result
}
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
$window = [Windows.Markup.XamlReader]::Parse($xaml)
$ui = @{ Window = $window }
foreach ($name in 'First', 'Second', 'Cat', 'Head', 'Under', 'Body') { $ui[$name] = $window.FindName($name) }
$window.Title = $(if ($Remove) { 'Remove Magickat Downloader' } else { 'Magickat Downloader setup' })
try {  # read into memory, or uninstall couldn't delete it
    $stream = New-Object IO.MemoryStream(, [IO.File]::ReadAllBytes((Join-Path $here 'logo.ico')))
    $picture = [Windows.Media.Imaging.BitmapDecoder]::Create($stream, 'None', 'OnLoad').Frames | Sort-Object PixelWidth | Select-Object -Last 1
    $window.Icon = $picture; $ui.Cat.Source = $picture
} catch { }  # then without a cat
if ($Remove) { $ui.First.Background = '#C0392B'; $ui.First.BorderBrush = '#C0392B' }
$ui.First.Add_Click({ & $script:onFirst })
$ui.Second.Add_Click({ & $script:onSecond })
$window.Add_Closing({
    if (-not $script:busy) { return }
    if ($Remove) { $_.Cancel = $true } else { Stop-Steps; Save-Note }  # taking things away is quick, so let it finish
})
if ($Remove) { Show-Remove } else { Show-Setup }
$window.Add_ContentRendered({
    $window.Topmost = $true; $null = $window.Activate(); $window.Topmost = $false  # in front of the black window
    try { Set-Content -LiteralPath $Tell -Value 'open' } catch { }
})
$null = $window.ShowDialog()
Remove-Last
exit $script:result
