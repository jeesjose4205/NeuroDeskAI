// Local Windows speech grammar and guarded accessibility bridge.
// No microphone, file recording, networking, or command interpretation here.
using System;
using System.IO;
using System.Linq;
using System.Speech.AudioFormat;
using System.Speech.Recognition;
using System.Speech.Synthesis;
using System.Windows.Automation;
using System.Text;

class JarvisBridge {
    static readonly SpeechAudioFormatInfo Format = new SpeechAudioFormatInfo(
        16000, AudioBitsPerSample.Sixteen, AudioChannel.Mono);
    static SpeechRecognitionEngine Engine() {
        var language = SpeechRecognitionEngine.InstalledRecognizers()
            .First(r => r.Culture.TwoLetterISOLanguageName == "en");
        var engine = new SpeechRecognitionEngine(language);
        foreach (string phrase in new [] { "hey jarvis", "combined", "interrupt" }) {
            var b = new GrammarBuilder { Culture = language.Culture };
            if (phrase == "interrupt") {
                b.Append(new Choices("stop", "cancel", "enough", "be quiet", "pause",
                    "stop speaking", "jarvis stop", "resume", "continue", "wait"));
            } else {
                b.Append("hey jarvis");
                if (phrase == "combined") b.AppendWildcard();
            }
            engine.LoadGrammar(new Grammar(b) { Name = phrase });
        }
        return engine;
    }
    static string Match(SpeechRecognitionEngine engine, byte[] pcm) {
        using (var stream = new MemoryStream(pcm)) {
            engine.SetInputToAudioStream(stream, Format);
            try {
                var r = engine.Recognize(TimeSpan.FromSeconds(3));
                if (r == null) return "0 -";
                bool control = r.Grammar.Name == "interrupt";
                var words = r.Words.Take(2).ToArray();
                double score = control || words.Length < 2 ? r.Confidence : words.Average(w => w.Confidence);
                return Math.Round(100 * score) + " " + (control ? r.Text.ToLowerInvariant() : r.Grammar.Name);
            } finally { engine.SetInputToNull(); }
        }
    }
    static int Main(string[] args) {
        try {
            Console.OutputEncoding = new UTF8Encoding(false);
            if (args.Length > 0 && args[0] == "ui") return Interaction.Run(args);
            if (args.Length == 1 && args[0] == "selection") {
                var item = AutomationElement.FocusedElement;
                object pattern;
                if (item == null || item.Current.IsPassword ||
                    !item.TryGetCurrentPattern(TextPattern.Pattern, out pattern)) return 3;
                var selection = ((TextPattern)pattern).GetSelection();
                if (selection.Length != 1 || !item.Equals(AutomationElement.FocusedElement)) return 3;
                Console.Write(selection[0].GetText(8000));
                return 0;
            }
            using (var engine = Engine()) {
                if (args.Length == 1 && args[0] == "test") {
                    Console.WriteLine("Silence " + Match(engine, new byte[48000]));
                    using (var voice = new SpeechSynthesizer()) {
                        foreach (var phrase in new [] {"hey jarvis", "hey jarvis open notepad", "hello there", "stop"}) {
                            using (var output = new MemoryStream()) {
                                voice.SetOutputToAudioStream(output, Format);
                                voice.Speak(phrase);
                                voice.SetOutputToNull();
                                Console.WriteLine(phrase + " => " + Match(engine, output.ToArray()));
                            }
                        }
                    }
                    return 0;
                }
                using (var input = new BinaryReader(Console.OpenStandardInput())) {
                    Console.WriteLine("READY");
                    while (true) {
                        int count = input.ReadInt32();
                        if (count == 0) return 0;
                        if (count < 0 || count > 128000 || count % 2 != 0) return 2;
                        var bytes = input.ReadBytes(count);
                        if (bytes.Length != count) return 2;
                        Console.WriteLine(Match(engine, bytes));
                    }
                }
            }
        } catch (EndOfStreamException) { return 0; }
        catch (Exception error) {
            Console.Error.WriteLine(error.GetBaseException().Message);
            return 1;
        }
    }
}
