# -*- coding: utf-8 -*-
"""Exercise the real tiny-voca driver against a stubbed NVDA.

Inject stub modules into sys.modules before importing the driver, then drive
speak(), cancel() and terminate() through their real code paths. It needs no
live NVDA and no NVDA restart; onnxruntime and numpy come from the add-on's
own libs/.

Run from the repository root:

    py -3.13 tools/stub_harness.py

Exit status is 0 when every assertion passes.
"""

import array
import os
import shutil
import sys
import tempfile
import time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYNTH_DRIVERS = os.environ.get("TINY_VOCA_SYNTH_DRIVERS") or os.path.join(ROOT, "addon", "synthDrivers")
PAYLOAD = os.path.join(ROOT, ".payload", "models")
USER_CONFIG = tempfile.mkdtemp(prefix="tinyvoca-test-")

checks = []


def check(name, condition, detail=""):
	checks.append((name, bool(condition), detail))
	if not condition:
		print("FAIL  %s %s" % (name, detail))


# --- speech.commands ---------------------------------------------------------

speech = types.ModuleType("speech")
commands = types.ModuleType("speech.commands")


class IndexCommand:
	def __init__(self, index):
		self.index = index


class CharacterModeCommand:
	def __init__(self, state):
		self.state = state


class BreakCommand:
	def __init__(self, time=0):
		self.time = time


class RateCommand:
	def __init__(self, multiplier):
		self.multiplier = multiplier


class VolumeCommand:
	def __init__(self, multiplier):
		self.multiplier = multiplier


class LangChangeCommand:
	def __init__(self, lang=None):
		self.lang = lang


for cls in (IndexCommand, CharacterModeCommand, BreakCommand, RateCommand, VolumeCommand, LangChangeCommand):
	setattr(commands, cls.__name__, cls)
speech.commands = commands
sys.modules["speech"] = speech
sys.modules["speech.commands"] = commands

# --- logHandler --------------------------------------------------------------

logModule = types.ModuleType("logHandler")


class _Log:
	def __init__(self):
		self.errors = []
		self.warnings = []

	def debug(self, *args, **kwargs):
		pass

	def debugWarning(self, *args, **kwargs):
		pass

	def warning(self, *args, **kwargs):
		self.warnings.append(args)

	def error(self, *args, **kwargs):
		self.errors.append(args)
		if kwargs.get("exc_info"):
			import traceback
			traceback.print_exc()


log = _Log()
logModule.log = log
sys.modules["logHandler"] = logModule

# --- addonHandler ------------------------------------------------------------

addonHandler = types.ModuleType("addonHandler")
addonHandler.initTranslation = lambda: None
sys.modules["addonHandler"] = addonHandler

# --- nvwave ------------------------------------------------------------------

nvwave = types.ModuleType("nvwave")


class AudioPurpose:
	SPEECH = "speech"
	SOUNDS = "sounds"


class WavePlayer:
	instances = []

	def __init__(self, channels, samplesPerSec, bitsPerSample, outputDevice=None, wantDucking=False, purpose=None):
		self.feeds = []
		self.stopped = 0
		self.paused = []
		self.closed = False
		self.rate = samplesPerSec
		WavePlayer.instances.append(self)

	def feed(self, data, *args, **kwargs):
		self.feeds.append(bytes(data))

	def idle(self):
		pass

	def stop(self):
		self.stopped += 1

	def pause(self, switch):
		self.paused.append(switch)

	def close(self):
		self.closed = True


nvwave.WavePlayer = WavePlayer
nvwave.AudioPurpose = AudioPurpose
sys.modules["nvwave"] = nvwave

# --- synthDriverHandler ------------------------------------------------------

sdh = types.ModuleType("synthDriverHandler")


class _Notifier:
	def __init__(self, name):
		self.name = name
		self.events = []

	def notify(self, **kwargs):
		self.events.append(kwargs.get("index"))


synthDoneSpeaking = _Notifier("done")
synthIndexReached = _Notifier("index")


class VoiceInfo:
	def __init__(self, id, displayName, language=None):
		self.id = id
		self.displayName = displayName
		self.language = language


class LanguageInfo:
	def __init__(self, id):
		self.id = id


class DriverSetting:
	def __init__(self, id, displayName, availableInSettingsRing=False, **kwargs):
		self.id = id
		self.displayName = displayName


class SynthDriver:
	@classmethod
	def VoiceSetting(cls):
		return DriverSetting("voice", "&Voice", True)

	@classmethod
	def RateSetting(cls, minStep=1):
		return DriverSetting("rate", "&Rate", True)

	@classmethod
	def VolumeSetting(cls, minStep=1):
		return DriverSetting("volume", "&Volume", True)

	@classmethod
	def PitchSetting(cls, minStep=1):
		return DriverSetting("pitch", "&Pitch", True)

	def __init__(self):
		pass


sdh.VoiceInfo = VoiceInfo
sdh.LanguageInfo = LanguageInfo
sdh.DriverSetting = DriverSetting
sdh.SynthDriver = SynthDriver
sdh.synthDoneSpeaking = synthDoneSpeaking
sdh.synthIndexReached = synthIndexReached
sys.modules["synthDriverHandler"] = sdh

# --- config ------------------------------------------------------------------

class _Conf(dict):
	"""A dict that also carries ConfigManager's ``spec`` attribute."""

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self.spec = {}


config = types.ModuleType("config")
config.conf = _Conf({
	"audio": {"outputDevice": None},
	"speech": {"outputDevice": None},
	"tinyVocaTts": {"model": "tiny-voca"},
})
sys.modules["config"] = config

# --- globalVars --------------------------------------------------------------

globalVars = types.ModuleType("globalVars")
globalVars.appArgs = types.SimpleNamespace(configPath=USER_CONFIG)
sys.modules["globalVars"] = globalVars

# --- the real driver ---------------------------------------------------------

sys.path.insert(0, SYNTH_DRIVERS)
import tinyVocaTts  # noqa: E402


def waitFor(predicate, timeout=10.0):
	deadline = time.time() + timeout
	while time.time() < deadline:
		if predicate():
			return True
		time.sleep(0.02)
	return False


def int16Samples(data):
	samples = array.array("h")
	samples.frombytes(data)
	return samples


def installModel(modelId):
	"""Place a downloaded pack where the registry expects it."""
	source = os.path.join(PAYLOAD, modelId)
	target = os.path.join(USER_CONFIG, "tinyVocaTts", "models", modelId)
	os.makedirs(target, exist_ok=True)
	for remote, local in (
		("onnx/model.onnx", "model.onnx"),
		("config.json", "config.json"),
		("onnx/model.json", "model.json"),
		("LICENSE", "LICENSE"),
	):
		shutil.copyfile(
			os.path.join(source, remote.replace("/", os.sep)),
			os.path.join(target, local),
		)
	return target


def installPack(modelId):
	"""Copy a complete payload pack (model plus front end) into the user dir."""
	source = os.path.join(ROOT, ".payload", "packs", modelId)
	target = os.path.join(USER_CONFIG, "tinyVocaTts", "models", modelId)
	if os.path.isdir(target):
		shutil.rmtree(target)
	shutil.copytree(
		source,
		target,
		ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
	)
	return target


def run():
	check("check()", tinyVocaTts.SynthDriver.check())
	driver = tinyVocaTts.SynthDriver()
	player = WavePlayer.instances[-1]

	check("voices", set(driver._get_availableVoices()) == {"en-US:F2", "en-US:M2"})
	check("rate default", driver._get_rate() == 50)
	check("volume default", driver._get_volume() == 100)
	check("pitch default", driver._get_pitch() == 50)
	check("speed midpoint", abs(driver._speed(50) - 1.0) < 1e-9)
	check("pitch midpoint", abs(driver._pitchShift(50)) < 1e-9)
	check("speed clamps", driver._speed(0) == tinyVocaTts._MIN_SPEED and driver._speed(100) == tinyVocaTts._MAX_SPEED)

	# --- normal utterance with indexes, two voices -------------------------
	for voice in ("en-US:F2", "en-US:M2"):
		driver._set_voice(voice)
		player.feeds.clear()
		synthDoneSpeaking.events.clear()
		synthIndexReached.events.clear()
		driver.speak(["Hello there.", tinyVocaTts.IndexCommand(1), "Second sentence.", tinyVocaTts.IndexCommand(2)])
		check("done %s" % voice, waitFor(lambda: len(synthDoneSpeaking.events) == 1))
		check("indexes %s" % voice, synthIndexReached.events == [1, 2], str(synthIndexReached.events))
		total = sum(len(feed) for feed in player.feeds)
		check("audio %s" % voice, total > 20000, "%d bytes" % total)
		first = int16Samples(player.feeds[0])
		peak = max(abs(value) for value in first) if first else 0
		loud = [index for index, value in enumerate(first) if peak and abs(value) > peak * 0.02]
		check("trimmed lead %s" % voice, loud and loud[0] < 0.05 * 24000, "lead=%s" % (loud[0] if loud else None))
		check("done once %s" % voice, len(synthDoneSpeaking.events) == 1, str(synthDoneSpeaking.events))

	# --- empty text still fires indexes and done --------------------------
	synthDoneSpeaking.events.clear()
	synthIndexReached.events.clear()
	driver.speak([tinyVocaTts.IndexCommand(7), "   "])
	check("empty indexes", synthIndexReached.events == [7], str(synthIndexReached.events))
	check("empty done", synthDoneSpeaking.events == [None], str(synthDoneSpeaking.events))

	# --- BreakCommand inserts a real pause --------------------------------
	player.feeds.clear()
	synthDoneSpeaking.events.clear()
	driver.speak(["First part.", tinyVocaTts.BreakCommand(200), "Second part."])
	check("break done", waitFor(lambda: len(synthDoneSpeaking.events) == 1))
	check("break fed", sum(len(feed) for feed in player.feeds) > 30000)

	# --- rate, volume and pitch -------------------------------------------------
	driver._set_rate(100)
	driver._set_volume(0)
	driver._set_pitch(0)
	check("rate set", driver._get_rate() == 100)
	check("volume set", driver._get_volume() == 0)
	check("pitch set", driver._get_pitch() == 0)
	driver._set_volume(100)
	driver._set_rate(50)
	driver._set_pitch(50)

	# --- cancellation -----------------------------------------------------
	player.feeds.clear()
	synthDoneSpeaking.events.clear()
	driver.speak(["This is a fairly long sentence that should be cancelled before it finishes playing."])
	driver.cancel()
	time.sleep(0.3)
	check("cancel stops audio", player.stopped >= 1)

	# --- character mode --------------------------------------------------
	player.feeds.clear()
	synthDoneSpeaking.events.clear()
	driver.speak([tinyVocaTts.CharacterModeCommand(True), "abc"])
	check("char mode done", waitFor(lambda: len(synthDoneSpeaking.events) == 1))
	check("char mode audio", sum(len(feed) for feed in player.feeds) > 4000)

	# --- terminate -------------------------------------------------------
	driver.terminate()
	check("player closed", player.closed)

	# --- model packs ------------------------------------------------------
	if os.path.isdir(PAYLOAD):
		import tinyVocaTts.registry as registry

		check(
			"catalog ids",
			{"tiny-voca", "tiny-voca-english", "micro-voca-english", "tiny-voca-ptbr", "tiny-voca-turkish", "tiny-voca-arabic", "tiny-voca-zh", "tiny-voca-vi", "tiny-voca-persian", "tiny-voca-indic-30m"}
			<= {pack["id"] for pack in registry.models()},
		)
		for modelId in ("tiny-voca-english", "micro-voca-english"):
			installModel(modelId)
			check("%s installed" % modelId, registry.isInstalled(registry.find(modelId)))

		config.conf["tinyVocaTts"]["model"] = "tiny-voca-english"
		english = tinyVocaTts.SynthDriver()
		englishPlayer = WavePlayer.instances[-1]
		check("english voices", len(english._get_availableVoices()) == 8)
		check("english voice id", english._get_voice() == "en-US:a000")
		englishPlayer.feeds.clear()
		synthDoneSpeaking.events.clear()
		english.speak(["Hello from the eight voice model."])
		check("english done", waitFor(lambda: len(synthDoneSpeaking.events) == 1))
		check("english audio", sum(len(feed) for feed in englishPlayer.feeds) > 20000)
		english.terminate()

		config.conf["tinyVocaTts"]["model"] = "micro-voca-english"
		micro = tinyVocaTts.SynthDriver()
		microPlayer = WavePlayer.instances[-1]
		check("micro voices", len(micro._get_availableVoices()) == 8)
		microPlayer.feeds.clear()
		synthDoneSpeaking.events.clear()
		micro.speak(["Hello from the micro model."])
		check("micro done", waitFor(lambda: len(synthDoneSpeaking.events) == 1))
		check("micro audio", sum(len(feed) for feed in microPlayer.feeds) > 20000)
		micro.terminate()

		config.conf["tinyVocaTts"]["model"] = "tiny-voca"
		lazy = tinyVocaTts.SynthDriver()
		lazyPlayer = WavePlayer.instances[-1]
		check("default voices", len(lazy._get_availableVoices()) == 2)
		config.conf["tinyVocaTts"]["model"] = "tiny-voca-english"
		lazyPlayer.feeds.clear()
		synthDoneSpeaking.events.clear()
		lazy.speak(["Switching models on the worker."])
		check("lazy done", waitFor(lambda: len(synthDoneSpeaking.events) == 1))
		check("lazy voices", len(lazy._get_availableVoices()) == 8)
		check("lazy audio", sum(len(feed) for feed in lazyPlayer.feeds) > 10000)
		lazy.terminate()

		# --- Portuguese pack with its own front end ---------------------
		ptbrSource = os.path.join(ROOT, ".payload", "packs", "tiny-voca-ptbr")
		if os.path.isdir(ptbrSource):
			installPack("tiny-voca-ptbr")
			config.conf["tinyVocaTts"]["model"] = "tiny-voca-ptbr"
			portuguese = tinyVocaTts.SynthDriver()
			portuguesePlayer = WavePlayer.instances[-1]
			check(
				"ptbr voices",
				set(portuguese._get_availableVoices()) == {"pt-BR:F_s4", "pt-BR:M_sm4"},
				str(list(portuguese._get_availableVoices())),
			)
			portuguesePlayer.feeds.clear()
			synthDoneSpeaking.events.clear()
			portuguese.speak(["Olá! Esta é a voz da SemFence."])
			check("ptbr done", waitFor(lambda: len(synthDoneSpeaking.events) == 1))
			check("ptbr audio", sum(len(feed) for feed in portuguesePlayer.feeds) > 20000)
			portuguese.terminate()
		else:
			print("SKIP Portuguese test: .payload/packs/tiny-voca-ptbr is absent")

		# --- Turkish pack with its own front end ------------------------
		turkishSource = os.path.join(ROOT, ".payload", "packs", "tiny-voca-turkish")
		if os.path.isdir(turkishSource):
			installPack("tiny-voca-turkish")
			config.conf["tinyVocaTts"]["model"] = "tiny-voca-turkish"
			turkish = tinyVocaTts.SynthDriver()
			turkishPlayer = WavePlayer.instances[-1]
			check(
				"turkish voices",
				set(turkish._get_availableVoices()) == {"tr-TR:tr_male", "tr-TR:tr_female"},
				str(list(turkish._get_availableVoices())),
			)
			turkishPlayer.feeds.clear()
			synthDoneSpeaking.events.clear()
			turkish.speak(["Yarın sabah saat onda merkez ofiste toplantı var."])
			check("turkish done", waitFor(lambda: len(synthDoneSpeaking.events) == 1))
			check("turkish audio", sum(len(feed) for feed in turkishPlayer.feeds) > 20000)
			turkish.terminate()
		else:
			print("SKIP Turkish test: .payload/packs/tiny-voca-turkish is absent")

		# --- Arabic pack with CATT diacritization -----------------------
		arabicSource = os.path.join(ROOT, ".payload", "packs", "tiny-voca-arabic")
		if os.path.isdir(arabicSource):
			installPack("tiny-voca-arabic")
			config.conf["tinyVocaTts"]["model"] = "tiny-voca-arabic"
			arabic = tinyVocaTts.SynthDriver()
			arabicPlayer = WavePlayer.instances[-1]
			arabicVoices = {
				"ar-SA:a000", "ar-SA:am6", "ar-SA:nf2", "ar-SA:nm2",
				"ar-SA:sf1", "ar-SA:sm3", "ar-SA:pf4", "ar-SA:pm2",
			}
			check(
				"arabic voices",
				set(arabic._get_availableVoices()) == arabicVoices,
				str(list(arabic._get_availableVoices())),
			)
			arabicPlayer.feeds.clear()
			synthDoneSpeaking.events.clear()
			arabic.speak(["مرحبًا بكم في عالم الذكاء الاصطناعي."])
			check("arabic done", waitFor(lambda: len(synthDoneSpeaking.events) == 1, 30.0))
			check("arabic audio", sum(len(feed) for feed in arabicPlayer.feeds) > 20000)
			arabic.terminate()
		else:
			print("SKIP Arabic test: .payload/packs/tiny-voca-arabic is absent")

		# --- Chinese pack with the zh front end -------------------------
		zhSource = os.path.join(ROOT, ".payload", "packs", "tiny-voca-zh")
		if os.path.isdir(zhSource):
			installPack("tiny-voca-zh")
			config.conf["tinyVocaTts"]["model"] = "tiny-voca-zh"
			chinese = tinyVocaTts.SynthDriver()
			chinesePlayer = WavePlayer.instances[-1]
			check(
				"zh voices",
				set(chinese._get_availableVoices()) == {"zh-CN:F", "zh-CN:M"},
				str(list(chinese._get_availableVoices())),
			)
			chinesePlayer.feeds.clear()
			synthDoneSpeaking.events.clear()
			chinese.speak(["你好，世界。"])
			check("zh done", waitFor(lambda: len(synthDoneSpeaking.events) == 1, 30.0))
			check("zh audio", sum(len(feed) for feed in chinesePlayer.feeds) > 10000)
			chinese.terminate()
		else:
			print("SKIP Chinese test: .payload/packs/tiny-voca-zh is absent")

		# --- Vietnamese pack with its HN-Vocos backend -----------------
		viSource = os.path.join(ROOT, ".payload", "packs", "tiny-voca-vi")
		if os.path.isdir(viSource):
			installPack("tiny-voca-vi")
			config.conf["tinyVocaTts"]["model"] = "tiny-voca-vi"
			vietnamese = tinyVocaTts.SynthDriver()
			viPlayer = WavePlayer.instances[-1]
			check(
				"vi voices",
				set(vietnamese._get_availableVoices())
				== {"vi-VN:Mai Anh", "vi-VN:Quỳnh Anh", "vi-VN:Trúc Ly"},
				str(list(vietnamese._get_availableVoices())),
			)
			viPlayer.feeds.clear()
			synthDoneSpeaking.events.clear()
			vietnamese.speak(["Xin chào, tôi là một mô hình chuyển văn bản thành giọng nói tiếng Việt."])
			check("vi done", waitFor(lambda: len(synthDoneSpeaking.events) == 1, 30.0))
			check("vi audio", sum(len(feed) for feed in viPlayer.feeds) > 10000)
			vietnamese.terminate()
		else:
			print("SKIP Vietnamese test: .payload/packs/tiny-voca-vi is absent")

		# --- Persian pack with its eSpeak front end -------------------
		faSource = os.path.join(ROOT, ".payload", "packs", "tiny-voca-persian")
		if os.path.isdir(faSource):
			installPack("tiny-voca-persian")
			config.conf["tinyVocaTts"]["model"] = "tiny-voca-persian"
			persian = tinyVocaTts.SynthDriver()
			faPlayer = WavePlayer.instances[-1]
			check(
				"fa voices",
				set(persian._get_availableVoices()) == {"fa-IR:fa_male", "fa-IR:fa_female"},
				str(list(persian._get_availableVoices())),
			)
			faPlayer.feeds.clear()
			synthDoneSpeaking.events.clear()
			persian.speak(["سلام دنیا، حال شما چطور است؟"])
			check("fa done", waitFor(lambda: len(synthDoneSpeaking.events) == 1, 30.0))
			check("fa audio", sum(len(feed) for feed in faPlayer.feeds) > 5000)
			persian.terminate()
		else:
			print("SKIP Persian test: .payload/packs/tiny-voca-persian is absent")

		# --- Indic 30M native C++/GGUF engine --------------------------
		indicSource = os.path.join(ROOT, ".payload", "packs", "tiny-voca-indic-30m")
		if os.path.isdir(indicSource):
			installPack("tiny-voca-indic-30m")
			config.conf["tinyVocaTts"]["model"] = "tiny-voca-indic-30m"
			indic = tinyVocaTts.SynthDriver()
			indicPlayer = WavePlayer.instances[-1]
			check(
				"indic voices",
				set(indic._get_availableVoices())
				== {
					"hi-IN:hi_f", "bn-IN:bn_f", "ur-PK:ur_f", "or-IN:or_f",
					"ta-IN:ta_f", "kn-IN:kn_f", "te-IN:te_f", "ml-IN:ml_f",
					"sa-IN:sa_f", "sd-PK:sd_f", "mni-IN:mni_f", "pa-IN:pa_f",
					"mr-IN:mr_f", "gu-IN:gu_f",
				},
				str(list(indic._get_availableVoices())),
			)
			indicPlayer.feeds.clear()
			synthDoneSpeaking.events.clear()
			indic.speak(["வணக்கம், எப்படி இருக்கிறீர்கள்?"])
			check("indic done", waitFor(lambda: len(synthDoneSpeaking.events) == 1, 60.0))
			check("indic audio", sum(len(feed) for feed in indicPlayer.feeds) > 10000)
			indic.terminate()
		else:
			print("SKIP Indic test: .payload/packs/tiny-voca-indic-30m is absent")

		config.conf["tinyVocaTts"]["model"] = "does-not-exist"
		check("fallback", registry.activePack()["id"] == "tiny-voca")
		config.conf["tinyVocaTts"]["model"] = "tiny-voca"
	else:
		print("SKIP model-pack tests: .payload/models is absent")

	check("no log errors", not log.errors, str(log.errors))

	failures = [row for row in checks if not row[1]]
	print("\n%d/%d assertions passed" % (len(checks) - len(failures), len(checks)))
	return 0 if not failures else 1


if __name__ == "__main__":
	sys.exit(run())
