# Currah uSpeech synth driver for NVDA.
# Copyright (C) 2026 Muhammed Musthafa R V Edappal
# This file is covered by the GNU General Public License, version 2 or later.
#
# A software allophone synthesiser in the SP0256-AL2 family, written from
# scratch. No ROM, no firmware, no chip data: the voice comes from our own
# formant tables and our own 12-pole LPC core.
#
# Two rules govern the shape of this file.
#
# Nothing may fail at import time. A synth driver that raises while it is being
# imported disappears from the synthesizer list, and if it was the selected
# synth the user is left with no speech at all, so every symbol is looked up
# defensively and the engine import is caught.
#
# speak() must do its work when it is called, not when it is iterated. NVDA's
# speech manager calls getSynth().speak(sequence) and discards the return value
# (see speech/manager.py, _pushNextSpeech), so a driver that is written as a
# generator plays nothing at all. The audio is played by the driver, and index
# and done notifications are reported back with synthIndexReached and
# synthDoneSpeaking.

import threading
import traceback
from collections import OrderedDict

from logHandler import log
import synthDriverHandler
from synthDriverHandler import SynthDriver as SynthDriverBase, VoiceInfo
from speech import commands as speechCommands

# --- notifications -----------------------------------------------------------
# NVDA 2025.1 and later expose these as actions; older versions have a
# Notification enum and the driver notifies through itself.
_NOTIFY_ACTIONS = True
synthIndexReached = getattr(synthDriverHandler, "synthIndexReached", None)
synthDoneSpeaking = getattr(synthDriverHandler, "synthDoneSpeaking", None)
Notification = getattr(synthDriverHandler, "Notification", None)
if synthIndexReached is None or synthDoneSpeaking is None:
	_NOTIFY_ACTIONS = False


def _notification_set():
	if _NOTIFY_ACTIONS:
		return {synthIndexReached, synthDoneSpeaking}
	if Notification is not None:
		return {
			getattr(Notification, "synthIndexReached", None),
			getattr(Notification, "synthDoneSpeaking", None),
		} - {None}
	return set()


# --- speech commands ---------------------------------------------------------
# Pulled one at a time, so a command class that moved or was removed cannot
# stop the driver from loading.
IndexCommand = getattr(speechCommands, "IndexCommand", None)
CharacterModeCommand = getattr(speechCommands, "CharacterModeCommand", None)
LangChangeCommand = getattr(speechCommands, "LangChangeCommand", None)
BreakCommand = getattr(speechCommands, "BreakCommand", None)
PitchCommand = getattr(speechCommands, "PitchCommand", None)
RateCommand = getattr(speechCommands, "RateCommand", None)
VolumeCommand = getattr(speechCommands, "VolumeCommand", None)
EndUtteranceCommand = getattr(speechCommands, "EndUtteranceCommand", None)

_SUPPORTED_COMMANDS = {
	cls
	for cls in (
		IndexCommand,
		CharacterModeCommand,
		LangChangeCommand,
		BreakCommand,
		PitchCommand,
		RateCommand,
		VolumeCommand,
	)
	if cls is not None
}


def _is(obj, cls):
	return cls is not None and isinstance(obj, cls)


# --- the engine --------------------------------------------------------------
# The engine is pure standard library, but if anything in it fails to import
# the driver still has to load and say why.
_ENGINE_ERROR = None
try:
	from .engine.voice import Voice
except Exception:
	Voice = None
	_ENGINE_ERROR = traceback.format_exc()
	log.error(
		"currah: the speech engine failed to import, so the Currah uSpeech "
		"synthesizer will not be offered.\n%s",
		_ENGINE_ERROR,
	)

FS_OUT = 22050
CHANNELS = 1
BITS = 16
BYTES_PER_SECOND = FS_OUT * CHANNELS * (BITS // 8)
FEED_BYTES = BYTES_PER_SECOND  # about a second of audio per feed

_TONE_BY_VARIANT = {"bright": 0, "normal": 1, "dark": 2}


def _setting(name, *args, **kwargs):
	"""Call one of NVDA's setting factories if this version still has it."""
	factory = getattr(SynthDriverBase, name, None)
	if factory is None:
		return None
	try:
		return factory(*args, **kwargs)
	except Exception:
		log.debugWarning("currah: could not create the %s setting" % (name,), exc_info=True)
		return None


class SynthDriver(SynthDriverBase):
	name = "currah"
	description = "Currah uSpeech"

	supportedSettings = tuple(
		s
		for s in (
			_setting("VoiceSetting"),
			_setting("VariantSetting"),
			_setting("RateSetting"),
			_setting("PitchSetting"),
			_setting("VolumeSetting"),
		)
		if s is not None
	)

	supportedCommands = _SUPPORTED_COMMANDS
	supportedNotifications = _notification_set()

	_availableVoices = OrderedDict(
		(
			("text", VoiceInfo("text", "Currah uSpeech", language="en")),
			("allophones", VoiceInfo("allophones", "Currah uSpeech (allophone strings)", language="en")),
		)
	)
	_availableVariants = OrderedDict(
		(
			("bright", "Bright"),
			("normal", "Normal"),
			("dark", "Dark"),
		)
	)

	@classmethod
	def check(cls):
		# False keeps NVDA on the previous synthesizer instead of leaving the
		# user with a silent one.
		return Voice is not None

	def __init__(self):
		super().__init__()
		if Voice is None:
			raise RuntimeError(
				"the Currah uSpeech engine failed to import; see the NVDA log"
			)
		self._voice = "text"
		self._variant = "normal"
		self._rate = 50
		self._pitch = 50
		self._volume = 100
		self._player = None
		self._engine = Voice(fs_out=FS_OUT)
		self._pitchMultiplier = 1.0
		self._rateMultiplier = 1.0
		self._volumeMultiplier = 1.0
		self._characterMode = False
		self._cancelled = False
		self._generation = 0
		self._lock = threading.Lock()

	# -- voice, variant and the usual settings --------------------------------
	def _get_voice(self):
		return self._voice

	def _set_voice(self, value):
		# An empty or unknown id can come from an older config file; fall back
		# rather than refusing to load, because a synth that will not load
		# leaves the user with no speech.
		self._voice = value if value in self._availableVoices else "text"

	def _getAvailableVoices(self):
		return self._availableVoices

	def _get_variant(self):
		return self._variant

	def _set_variant(self, value):
		self._variant = value if value in self._availableVariants else "normal"

	def _getAvailableVariants(self):
		return self._availableVariants

	def _get_language(self):
		return "en"

	def _get_availableLanguages(self):
		return {"en"}

	# -- audio ---------------------------------------------------------------
	def _get_player(self):
		if self._player is None:
			import nvwave

			try:
				self._player = nvwave.WavePlayer(
					channels=CHANNELS,
					samplesPerSec=FS_OUT,
					bitsPerSample=BITS,
					wantDucking=True,
				)
			except TypeError:
				# an NVDA whose WavePlayer does not take these keywords
				self._player = nvwave.WavePlayer(CHANNELS, FS_OUT, BITS)
			log.debug(
				"currah: audio player opened, %d channel(s), %d Hz, %d bit"
				% (CHANNELS, FS_OUT, BITS)
			)
		return self._player

	def _notify(self, which, index=None):
		try:
			if _NOTIFY_ACTIONS:
				if which == "done":
					synthDoneSpeaking.notify(synth=self)
				else:
					synthIndexReached.notify(synth=self, index=index)
			elif Notification is not None:
				name = "synthDoneSpeaking" if which == "done" else "synthIndexReached"
				enum = getattr(Notification, name, None)
				if enum is not None:
					if which == "done":
						self.notify(enum)
					else:
						self.notify(enum, index=index)
		except Exception:
			log.debugWarning("currah: could not notify %s" % (which,), exc_info=True)

	# -- rendering -----------------------------------------------------------
	def _render(self, text):
		mode = "allophones" if self._voice == "allophones" else "text"
		tone = _TONE_BY_VARIANT.get(self._variant, 1)
		pitch = Voice.nvda_pitch_to_scale(self._pitch) * self._pitchMultiplier
		speed = Voice.nvda_rate_to_speed(self._rate) * self._rateMultiplier
		volume = (self._volume / 100.0) * self._volumeMultiplier
		pcm = self._engine.render_text_pcm(
			text,
			mode=mode,
			pitch=pitch,
			speed=speed,
			volume=volume,
			tone=tone,
		)
		if pcm and len(pcm) % (CHANNELS * (BITS // 8)) != 0:
			log.error("currah: rendered audio is not a whole number of frames")
		return pcm

	@staticmethod
	def _chunks(text, limit=160):
		"""Split long text into speakable pieces.

		NVDA can hand the synth a whole document in one string, and the text is
		split at sentence ends so an interrupt lands quickly.
		"""
		pieces = []
		current = []
		length = 0
		for ch in text:
			current.append(ch)
			length += 1
			if ch in ".!?;:\n" or (ch == "," and length > 80) or length >= limit:
				pieces.append("".join(current))
				current = []
				length = 0
		if current:
			pieces.append("".join(current))
		return [p for p in pieces if p.strip()]

	@staticmethod
	def _clean(text):
		# control characters other than newline/tab are not speech
		out = []
		for ch in text:
			if ch in "\n\t":
				out.append(" ")
			elif ord(ch) < 32:
				continue
			else:
				out.append(ch)
		return "".join(out)

	# -- the synth driver interface ------------------------------------------
	def _log_utterance(self, items, generation):
		texts = sum(1 for i in items if isinstance(i, str))
		indexes = sum(1 for i in items if _is(i, IndexCommand))
		log.info(
			"currah: speaking %d text item(s), %d index command(s), "
			"%d Hz, %d channel(s), %d bit, rate %d, pitch %d, volume %d"
			% (texts, indexes, FS_OUT, CHANNELS, BITS, self._rate, self._pitch, self._volume)
		)

	def speak(self, speechSequence):
		"""Speak the sequence now.

		The work happens on a worker thread so that a long utterance cannot
		block NVDA's main thread while the audio buffer is full, but it starts
		immediately: speak() itself never waits for iteration.
		"""
		with self._lock:
			self._generation += 1
			generation = self._generation
		self._cancelled = False
		try:
			items = list(speechSequence)
		except Exception:
			log.error("currah: could not read the speech sequence", exc_info=True)
			self._notify("done")
			return
		self._log_utterance(items, generation)
		thread = threading.Thread(
			target=self._speak_worker,
			args=(items, generation),
			name="currahSpeech",
			daemon=True,
		)
		thread.start()

	def _stale(self, generation):
		return self._cancelled or generation != self._generation

	def _speak_worker(self, items, generation):
		try:
			self._speak_items(items, generation)
		except Exception:
			log.error("currah: speech failed", exc_info=True)
			if not self._stale(generation):
				self._notify("done")

	def _speak_items(self, items, generation):
		player = self._get_player()
		pending = bytearray()
		feeds = 0

		def flush(onDone=None):
			nonlocal pending, feeds
			if self._stale(generation):
				pending = bytearray()
				return
			if pending:
				data = bytes(pending)
				pending = bytearray()
				player.feed(data, onDone=onDone)
				feeds += 1
				if feeds == 1:
					log.info(
						"currah: first buffer %d bytes (%.2f s), %d Hz, %d channel(s), %d bit"
						% (len(data), len(data) / float(BYTES_PER_SECOND), FS_OUT, CHANNELS, BITS)
					)
			elif onDone is not None:
				onDone()

		for item in items:
			if self._stale(generation):
				return
			if isinstance(item, str):
				text = self._clean(item)
				if not text.strip():
					continue
				for chunk in self._chunks(text):
					if self._stale(generation):
						return
					try:
						pcm = self._render(chunk)
					except Exception:
						log.error(
							"currah: rendering failed for %r" % (chunk,), exc_info=True
						)
						continue
					if pcm:
						pending += pcm
					if len(pending) >= FEED_BYTES:
						flush()
			elif _is(item, IndexCommand):
				index = item.index
				flush(
					onDone=lambda i=index, g=generation: self._on_index(i, g)
				)
			elif _is(item, BreakCommand):
				samples = int(max(0.0, float(item.time)) * FS_OUT)
				if samples:
					pending += b"\x00\x00" * samples
			elif _is(item, PitchCommand):
				self._pitchMultiplier = float(item.multiplier)
			elif _is(item, RateCommand):
				self._rateMultiplier = float(item.multiplier)
			elif _is(item, VolumeCommand):
				self._volumeMultiplier = float(item.multiplier)
			elif _is(item, CharacterModeCommand):
				self._characterMode = bool(item.state)
			elif _is(item, LangChangeCommand) or _is(item, EndUtteranceCommand):
				pass
			else:
				log.debug("currah: ignoring %r" % (item,))
		flush(onDone=lambda g=generation: self._on_done(g))
		if feeds == 0:
			log.info("currah: produced no audio for this utterance")
		else:
			log.info("currah: utterance queued in %d feed(s)" % feeds)

	def _on_index(self, index, generation):
		if self._stale(generation):
			return
		self._notify("index", index)

	def _on_done(self, generation):
		if self._stale(generation):
			return
		self._notify("done")

	def cancel(self):
		with self._lock:
			self._generation += 1
		self._cancelled = True
		if self._player is not None:
			try:
				self._player.stop()
			except Exception:
				log.debugWarning("currah: stop failed", exc_info=True)

	def pause(self, switch):
		if self._player is not None:
			try:
				self._player.pause(switch)
			except Exception:
				log.debugWarning("currah: pause failed", exc_info=True)

	def terminate(self):
		super().terminate()
		with self._lock:
			self._generation += 1
		self._cancelled = True
		if self._player is not None:
			try:
				self._player.close()
			except Exception:
				pass
			self._player = None
