import logging

from EnlightenPlugin import EnlightenPluginBase
from wasatch.DeviceID import DeviceID
from wasatch.IDSCamera import IDSCamera

log = logging.getLogger(__name__)

class IDSPeak(EnlightenPluginBase):
    """
    Tell the Controller to attempt to connect to an IDS camera via the IDSPeak SDK.
    """
    
    def get_configuration(self):
        self.name = "IDS Peak"
        self.streaming = False
        self.process_requests = False
        
        spec = self.ctl.current_spectrometer()
        if spec.settings.eeprom.detector == "IMX662":
            self.height = 1096
            self.width = 1936
        elif spec.settings.eeprom.detector == "IMX664":
            self.height = 1536
            self.width = 2704
        else:
            self.height = 1096
            self.width = 1936

        choices = IDSCamera.SUPPORTED_CONVERSIONS
        
        # self.field(name="Connect", direction="input", datatype="button", callback=self.connect_callback, tooltip="Attempt to connect to an IDS camera via the IDSPeak SDK")
        self.field(name="Format Name",direction="input", datatype="combobox", choices=choices, callback=self.format_callback, tooltip="Image format used for vertical binning")
        self.field(name="Start Line", direction="input", datatype=int, initial=0, minimum=0, maximum=self.height, callback=self.roi_callback, tooltip="Vertical ROI start line")
        self.field(name="Stop Line",  direction="input", datatype=int, initial=self.height, minimum=0, maximum=self.height, callback=self.roi_callback, tooltip="Vertical ROI stop line")

        device_id = DeviceID(label="IDSPeak")
        log.debug(f"adding to other_device_ids: {device_id}")
        self.ctl.other_device_ids.add(device_id)

        # The IDS camera is not yet configured to directly control a laser 
        # (although it could, via its GPIO port). For now, if IDSPeak is running,
        # redirect laser control to "any other" connected spectrometer which 
        # happens to provide a laser.
        self.ctl.laser_control.set_current_spectrometer_callback(self.get_spectrometer_with_laser)

    def disconnect(self):
        self.ctl.laser_control.set_current_spectrometer_callback(None)
        super().disconnect()

    def get_spectrometer_with_laser(self):
        """
        This method is provided to override ctl.multispec.current_spectrometer().
        It returns a handle to the first connected enlighten.devices.Spectrometer with
        a laser, or None if one can't be found
        """
        for spec in self.ctl.multispec.get_spectrometers():
            if spec.settings and spec.settings.eeprom and spec.settings.eeprom.has_laser:
                return spec

    def update_visibility(self):
        """
        Something has happened -- a new spectrometer may have connected -- so update field state.
        """
        log.debug("update_visibility: called")
        spec = self.ctl.current_spectrometer()
        if spec is None:
            log.debug("update_visibility: no spec")
            return

        if "IDSPeak" not in str(spec.device_id):
            self.ctl.marquee.error("IDSPeak plugin can only be used with IDSPeak spectrometers")
            return

        start_line = spec.settings.eeprom.roi_vertical_region_1_start
        stop_line  = spec.settings.eeprom.roi_vertical_region_1_end
        log.debug(f"update_visibility: updating widgets to ({start_line}, {stop_line})")

        self.get_widget_from_name("Start Line").setValue(start_line)
        self.get_widget_from_name("Stop Line") .setValue(stop_line)

    def roi_callback(self):
        spec = self.ctl.current_spectrometer()
        
        if spec is None:
            return

        start_line = int(self.get_widget_from_name("Start Line").value())
        stop_line  = int(self.get_widget_from_name("Stop Line") .value())

        if start_line >= stop_line or start_line < 0 or stop_line > self.height:
            log.debug(f"invalid range: ({start_line}, {stop_line})")
            return

        spec.settings.eeprom.roi_vertical_region_1_start = start_line
        spec.settings.eeprom.roi_vertical_region_1_end   = stop_line
        spec.change_device_setting("vertical_binning", (start_line, stop_line))
        
    def format_callback(self):
        spec = self.ctl.current_spectrometer()
        if spec is None:
            return

        if "IDSPeak" not in str(spec.device_id):
            self.ctl.marquee.error("IDSPeak plugin can only be used with IDSPeak spectrometers")
            return

        format_name = self.get_widget_from_name("Format Name").currentText()
        spec.change_device_setting("output_format_name", format_name)
