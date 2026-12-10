# -*- coding: utf-8 -*-
# Global plugin for tiny-voca TTS.
#
# Its job is to add a settings category where the user can choose a model pack
# and download additional English packs. A synthesizer driver cannot add NVDA
# settings by itself, so this companion plugin exists for that purpose.
#
# This file is covered by the GNU General Public License.

import importlib.util
import os
import threading
import webbrowser

import config
import globalPluginHandler
import gui
import synthDriverHandler
import wx
from gui.settingsDialogs import SettingsPanel
from logHandler import log

import addonHandler

addonHandler.initTranslation()

from . import download
from . import updates

_GLOBAL_DIR = os.path.dirname(os.path.abspath(__file__))
_ADDON_DIR = os.path.dirname(os.path.dirname(_GLOBAL_DIR))
_DRIVER_DIR = os.path.join(_ADDON_DIR, "synthDrivers", "tinyVocaTts")
_REGISTRY_PATH = os.path.join(_DRIVER_DIR, "registry.py")

_registryModule = None


def registry():
	"""Load registry.py by path so this plugin does not import the driver.

	Importing synthDrivers.tinyVocaTts would load numpy and onnxruntime just
	to show a settings panel. registry.py is stdlib-only, so it is loaded
	directly instead.
	"""
	global _registryModule
	if _registryModule is None:
		spec = importlib.util.spec_from_file_location(
			"tinyVocaTts_registry", _REGISTRY_PATH
		)
		module = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(module)
		_registryModule = module
	return _registryModule


def registerConfigSpec():
	try:
		registry().registerConfigSpec()
	except Exception:
		log.debugWarning("tiny-voca: could not register the config spec", exc_info=True)


def _reloadSynth():
	"""Recreate the driver so NVDA rebuilds the voice list for the new pack."""
	try:
		synth = synthDriverHandler.getSynth()
		if synth is not None and getattr(synth, "name", None) == "tinyVocaTts":
			synthDriverHandler.setSynth("tinyVocaTts", False)
	except Exception:
		log.error("tiny-voca: could not reload the synthesizer", exc_info=True)


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		registerConfigSpec()
		try:
			gui.settingsDialogs.NVDASettingsDialog.categoryClasses.append(
				ModelSettingsPanel
			)
		except Exception:
			log.debugWarning("tiny-voca: could not register the settings panel", exc_info=True)

	def terminate(self):
		try:
			gui.settingsDialogs.NVDASettingsDialog.categoryClasses.remove(
				ModelSettingsPanel
			)
		except (ValueError, AttributeError):
			pass
		super().terminate()


class ModelSettingsPanel(SettingsPanel):
	# Translators: title of the add-on's settings category
	title = _("tiny-voca TTS")

	def makeSettings(self, settingsSizer):
		self._registry = registry()
		self._models = self._registry.models()
		self._alive = True
		self._cancelEvent = None
		self._thread = None

		sHelper = gui.guiHelper.BoxSizerHelper(self, sizer=settingsSizer)

		# Translators: label for the active model selector
		self._choice = sHelper.addLabeledControl(
			_("&Model:"), wx.Choice, choices=[]
		)
		self._refreshChoice(self._registry.activeId())

		self._details = wx.StaticText(self, label="")
		self._details.Wrap(self._wrapWidth())
		sHelper.addItem(self._details)

		# Translators: label above the list of downloadable model packs
		sHelper.addItem(wx.StaticText(self, label=_("Model &packs:")))
		self._list = wx.ListBox(self, choices=[])
		sHelper.addItem(self._list)

		buttons = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: button to download the selected model pack
		self._downloadButton = wx.Button(self, label=_("&Download"))
		# Translators: button to remove the selected downloaded model pack
		self._removeButton = wx.Button(self, label=_("&Remove"))
		buttons.Add(self._downloadButton, 0, wx.RIGHT, 8)
		buttons.Add(self._removeButton)
		sHelper.addItem(buttons)

		self._gauge = wx.Gauge(self, range=1000)
		sHelper.addItem(self._gauge)
		self._status = wx.StaticText(self, label="")
		self._status.Wrap(self._wrapWidth())
		sHelper.addItem(self._status)

		# Translators: label above the update controls
		sHelper.addItem(wx.StaticText(self, label=_("Updates:")))
		updateButtons = wx.BoxSizer(wx.HORIZONTAL)
		# Translators: button that asks GitHub for the latest release
		self._updateButton = wx.Button(self, label=_("Check for &updates"))
		# Translators: button that opens the latest release page
		self._releaseButton = wx.Button(self, label=_("Open release &page"))
		self._releaseButton.Enable(False)
		updateButtons.Add(self._updateButton, 0, wx.RIGHT, 8)
		updateButtons.Add(self._releaseButton)
		sHelper.addItem(updateButtons)
		self._updateStatus = wx.StaticText(self, label="")
		self._updateStatus.Wrap(self._wrapWidth())
		sHelper.addItem(self._updateStatus)
		self._releaseUrl = ""

		self._downloadButton.Bind(wx.EVT_BUTTON, self._onDownload)
		self._removeButton.Bind(wx.EVT_BUTTON, self._onRemove)
		self._updateButton.Bind(wx.EVT_BUTTON, self._onCheckUpdates)
		self._releaseButton.Bind(wx.EVT_BUTTON, self._onOpenRelease)
		self._list.Bind(wx.EVT_LISTBOX, self._onSelect)
		self.Bind(wx.EVT_WINDOW_DESTROY, self._onDestroy)

		self._refresh()

	def _wrapWidth(self):
		return self.GetSize().width or 600

	def _choiceLabel(self, pack):
		return _("%s - %d voices") % (pack["name"], len(pack.get("voices") or []))

	def _packLabel(self, pack):
		if pack.get("bundled"):
			# Translators: status of a model shipped inside the add-on
			status = _("bundled")
		elif self._registry.isInstalled(pack):
			# Translators: status of a downloaded model
			status = _("installed")
		else:
			status = _("download, %s") % self._registry.humanSize(
				sum(entry["size"] for entry in pack.get("files") or [])
			)
		# Translators: a model name followed by its status and voice count
		return _("%s - %s, %d voices") % (
			pack["name"], status, len(pack.get("voices") or [])
		)

	def _refreshChoice(self, selectedId):
		self._installed = [
			pack for pack in self._models if self._registry.isInstalled(pack)
		]
		self._choice.Clear()
		for pack in self._installed:
			self._choice.Append(self._choiceLabel(pack))
		for index, pack in enumerate(self._installed):
			if pack["id"] == selectedId:
				self._choice.SetSelection(index)
				return
		if self._installed:
			self._choice.SetSelection(0)

	def _selectedIndex(self):
		index = self._list.GetSelection()
		if index < 0 or index >= len(self._models):
			return 0
		return index

	def _selectedPack(self):
		return self._models[self._selectedIndex()]

	def _choicePack(self):
		index = self._choice.GetSelection()
		if 0 <= index < len(self._installed):
			return self._installed[index]
		return None

	def _refresh(self):
		index = self._selectedIndex()
		self._list.Clear()
		for pack in self._models:
			self._list.Append(self._packLabel(pack))
		if self._models:
			self._list.SetSelection(min(index, len(self._models) - 1))
		self._refreshChoice(self._registry.activeId())
		self._updateDetails()
		self._updateButtons()

	def _updateDetails(self):
		pack = self._selectedPack()
		lines = [pack.get("description") or pack.get("summary") or pack["name"]]
		voices = ", ".join(
			"%s (%s)" % (voice["key"], voice.get("label", ""))
			for voice in pack.get("voices") or []
		)
		if voices:
			# Translators: list of a model's voices
			lines.append(_("Voices: %s") % voices)
		if not pack.get("bundled"):
			# Translators: size of a model download
			lines.append(_("Download size: %s") % self._registry.humanSize(
				sum(entry["size"] for entry in pack.get("files") or [])
			))
		if pack.get("license"):
			# Translators: license of a model
			lines.append(_("License: %s") % pack["license"])
		if pack.get("source"):
			# Translators: upstream source of a model
			lines.append(_("Source: %s") % pack["source"])
		self._details.SetLabel("\n".join(lines))
		self._details.Wrap(self._wrapWidth())

	def _updateButtons(self):
		pack = self._selectedPack()
		busy = self._thread is not None and self._thread.is_alive()
		downloadable = (
			bool(pack.get("repo"))
			and not self._registry.isInstalled(pack)
			and not busy
		)
		removable = (
			not pack.get("bundled")
			and self._registry.isInstalled(pack)
			and not busy
		)
		self._downloadButton.Enable(downloadable)
		self._removeButton.Enable(removable)

	def _onSelect(self, event):
		self._updateDetails()
		self._updateButtons()

	def _onCheckUpdates(self, event):
		self._updateButton.Enable(False)
		self._releaseButton.Enable(False)
		self._updateStatus.SetLabel(_("Checking for updates..."))
		threading.Thread(target=self._updateWorker, daemon=True).start()

	def _updateWorker(self):
		try:
			info = updates.latestRelease()
		except Exception as error:
			wx.CallAfter(self._updateDone, None, error)
		else:
			wx.CallAfter(self._updateDone, info, None)

	def _updateDone(self, info, error):
		if not self._alive:
			return
		self._updateButton.Enable(True)
		if error is not None:
			self._updateStatus.SetLabel(_("Could not check for updates: %s") % error)
			return
		current = updates.currentVersion()
		latest = info.get("tag") or info.get("name") or ""
		self._releaseUrl = info.get("url") or ""
		self._releaseButton.Enable(bool(self._releaseUrl))
		if updates.isNewer(latest, current):
			self._updateStatus.SetLabel(
				_("Version %s is available (you have %s).") % (latest, current)
			)
		else:
			self._updateStatus.SetLabel(_("You are up to date (%s).") % current)

	def _onOpenRelease(self, event):
		if self._releaseUrl:
			webbrowser.open(self._releaseUrl)

	def _onDestroy(self, event):
		self._alive = False
		if self._cancelEvent is not None:
			self._cancelEvent.set()
		event.Skip()

	def _onDownload(self, event):
		pack = self._selectedPack()
		if not pack.get("repo") or self._registry.isInstalled(pack):
			return
		self._cancelEvent = threading.Event()
		self._gauge.SetValue(0)
		self._status.SetLabel(_("Downloading %s...") % pack["name"])
		self._setBusy(True)
		self._thread = threading.Thread(
			target=self._downloadWorker, args=(pack,), daemon=True
		)
		self._thread.start()

	def _setBusy(self, busy):
		self._choice.Enable(not busy)
		self._list.Enable(not busy)
		if busy:
			self._downloadButton.Enable(False)
			self._removeButton.Enable(False)
		else:
			self._updateButtons()

	def _downloadWorker(self, pack):
		def later(callback, *args):
			try:
				wx.CallAfter(callback, *args)
			except Exception:
				pass

		def report(done, total):
			later(self._onProgress, done, total)

		try:
			download.download(
				pack,
				self._registry.packDir(pack),
				progress=report,
				cancel=self._cancelEvent,
			)
		except download.DownloadCancelled:
			later(self._downloadDone, pack, None, True)
		except Exception as error:
			later(self._downloadDone, pack, error, False)
		else:
			later(self._downloadDone, pack, None, False)

	def _onProgress(self, done, total):
		if not self._alive:
			return
		if total:
			self._gauge.SetValue(int(1000 * done / total))
		self._status.SetLabel(
			_("%s of %s") % (self._registry.humanSize(done), self._registry.humanSize(total))
		)

	def _downloadDone(self, pack, error, cancelled):
		if not self._alive:
			return
		self._thread = None
		self._setBusy(False)
		if cancelled:
			self._status.SetLabel(_("Download cancelled."))
		elif error is not None:
			self._status.SetLabel(_("Download failed: %s") % error)
			wx.MessageBox(
				_("The model could not be downloaded:\n%s") % error,
				_("tiny-voca TTS"),
				wx.OK | wx.ICON_ERROR,
			)
		else:
			self._gauge.SetValue(1000)
			self._status.SetLabel(
				_("%s downloaded. Press OK to use it.") % pack["name"]
			)
			self._refresh()
			for index, model in enumerate(self._models):
				if model["id"] == pack["id"]:
					self._list.SetSelection(index)
					break
			self._refreshChoice(pack["id"])
			self._updateDetails()
			self._updateButtons()

	def _onRemove(self, event):
		pack = self._selectedPack()
		if pack.get("bundled") or not self._registry.isInstalled(pack):
			return
		if pack["id"] == self._registry.activeId():
			wx.MessageBox(
				_("Choose another model above before removing this one."),
				_("tiny-voca TTS"),
				wx.OK | wx.ICON_INFORMATION,
			)
			return
		if wx.MessageBox(
			_("Remove the %s model?") % pack["name"],
			_("tiny-voca TTS"),
			wx.YES_NO | wx.ICON_QUESTION,
		) != wx.YES:
			return
		download.remove(pack, self._registry.packDir(pack))
		self._refresh()
		self._status.SetLabel(_("%s removed.") % pack["name"])

	def onSave(self):
		try:
			pack = self._choicePack()
			if pack is not None:
				previous = self._registry.activeId()
				self._registry.setActiveId(pack["id"])
				if previous != pack["id"]:
					wx.CallAfter(_reloadSynth)
		except Exception:
			log.error("tiny-voca: could not save the selected model", exc_info=True)
		self._alive = False
		if self._cancelEvent is not None:
			self._cancelEvent.set()

	def onDiscard(self):
		self._alive = False
		if self._cancelEvent is not None:
			self._cancelEvent.set()
		super().onDiscard()
