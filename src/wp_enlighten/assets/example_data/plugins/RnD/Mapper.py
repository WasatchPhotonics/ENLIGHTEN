"""
This plugin is a front end in Enlighten to the x/y Mapper

##Features##
- 
- Buttons to move the mapper in x/y directions in micrometer (um) steps
- Row/Column fields to go to specific locations on the sample tray
- Location in millimeters from home
- Button to set your current location as cell 1
    - Beware, the mapping logic doesn't account for your start location
- The Scan all Samples button 
    - This uses whatever is designated as cell 1 as a start point
    - There is no logic to understand where you are starting so it will run as if you are at the beginning


Change Log:
- 12-29-2026
    - Removed references to USE_QT as it wasn't needed anymore
    - Updated the auto raman call to actually work without instantiating it a second time.
    - Updated version number to 1.3
- 08-03-2026    
    - Zero position button and related function removed (currently commented incase there is a use to keep it)
    - X Target and Y Target can no longer be negative
        - Individual steps via the 4 directional buttons will still move negative as needed.
    - The system goes "home" at startup
    - Various debug logs added
    - Framework for micrometer (um) movement added
    - a sleep of 0.5 added to home_mapper
    - the directional controls (forward, back, right and left) funtion using the um scale for fine control
    - Version updated to 1.1
- 08-04-2026    
    - Updated update_display to allow for changes in um and mm
- ?
    - Removed all that pesky commented code
    - Initial startup homes to 0,0 to set initial values then moves to the approximate location of cell 1
    - Scan All Samples button added and takes Auto-Raman measurements of all cells on the sample plate
    - Single Acquisition button added to take a single Auto-Raman measurement
        - And then removed because we have a button for this in Enlighten....the Auto-Raman button...
    - Set Cell 1 Button added
        - Sets whatever your current position is as cell 1
    - Home Mapper button removed
    - Version updated to 1.2, so fancy
- 11-12-2026
    - Updated the start cell 1 values to reflect being able to reach the first row
    - Set common.USE_QT to false in the configuration to prevent errors
        - This allows use of the plugin with version 4.3+

Questions:
- currently completes the X-axis movement then the Y-axis movement, can/should we do both simultaneously? 
- Should the directional controls work from the camera perspective?

To Do:
- Shortcut keys for the fine tuning directional controls?
- Make sure it updates the position properly after initial startup
- Set the laser power to 5%
    - Alternative is a msg box that informs that the laser power is at/above 10% and asks for confirmation
    - Should this be done?  Enlighten has controls for laser power that are easily accessible
- Clean up more of the commented code

Issues:
"""

import logging
import time

from wp_enlighten.post_processing.AutoRamanFeature import AutoRamanFeature
from wp_enlighten import common
from EnlightenPlugin import EnlightenPluginBase
from EnlightenPlugin import EnlightenPluginRequest

from .MapperFiles import MapperArduino

log = logging.getLogger(__name__)

class Mapper(EnlightenPluginBase):

    VERSION = "1.3"

    ############################################################################
    # Lifecycle
    ############################################################################

    def get_configuration(self):
        #Cell Locations....maybe a better way?
        self.cell_1_x = 18
        self.cell_1_y = 146
        self.center_distance = 5
        self.count = 0
        self.scan_running = False
        self.single_run = False
        self.target_x = 1
        self.target_y = 1
        self.position_x = self.cell_1_x
        self.position_y = self.cell_1_y
        self.step_size = 1
        
        self.name = f"Mapper {self.VERSION}"

        self.field(
            name="X Position (mm)",
            direction="output",
            datatype=float,
            precision=2,
            initial=0.00,
            tooltip="Current X Position of the Mapper",
        )

        self.field(
            name="Y Position (mm)",
            direction="output",
            datatype=float,
            precision=2,
            initial=0.00,
            tooltip="Current Y Position of the Mapper",
        )
        
        self.field(name = "Step Size (um)",
           direction="input", 
           datatype=float, 
           precision=2,
           initial=1.0, 
           minimum=0.0,
           maximum = 1000.0,
           callback=self.update_variables,
           tooltip="How far to move the mapper in x/y in a single step")

        self.field(
            name="Left",
            datatype="button",
            callback=self.step_left,
            tooltip="Move Left by a Single Step"
        )
        self.field(
            name="Right",
            datatype="button",
            callback=self.step_right,
            tooltip="Move Right by a Single Step"
        )
        self.field(
            name="Forward",
            datatype="button",
            callback=self.step_forward,
            tooltip="Move Forward by a Single Step"
        )
        self.field(
            name="Back",
            datatype="button",
            callback=self.step_back,
            tooltip="Move Back by a Single Step"
        )

        self.field(name="Row Value:", 
           direction="input", 
           datatype=int,
           initial=1, 
           minimum=1,
           maximum=27,
           callback=self.update_variables,
           tooltip="Which row to move the mapper to")
        
        self.field(name="Column Value:", 
           direction="input", 
           datatype=int, 
           initial=1, 
           minimum=1,
           maximum=4,
           callback=self.update_variables,
           tooltip="Which column to move the mapper to")        
        
        self.field(
            name="Move to Sample Cell",
            datatype="button",
            callback=self.move_to_target,
            tooltip="Move to the indicated cell"
        )
        
        #self.field(
            #name = "Single Acquisition",
            #datatype = "button",
            #callback = self.take_auto_raman,
            #tooltip = "Take a single auto-raman acquisition"
        #)
        
        self.field(
            name = "Scan All Samples",
            datatype = "button",
            callback = self.run_mapping,
            tooltip = "Takes sample measurement using Auto-Raman on all samples"
        )
        
        self.field(
            name = "Set Cell 1",
            datatype = "button",
            callback = self.set_cell_1,
            tooltip = "Sets the current mapper location as cell 1"
        )

        self.has_other_graph = False
        self.block_enlighten = False

        # ###########################
        # Mapper Definitions
        # ########################### 
        self.mapper = MapperArduino.Mapper()
        #self.arf = AutoRamanFeature(self.ctl)
        self.arf = self.ctl.auto_raman
        
        # Moves to home to set the initial location
        self.home_mapper()
        
        # Moves to the target, in this case cell 1
        self.mapper.x.move_absolute_mm(self.cell_1_x)
        self.mapper.y.move_absolute_mm(self.cell_1_y)
        
    ############################################################################
    # Mapper Functions
    ############################################################################
        
    def process_request(self, request: EnlightenPluginRequest):
        pr = request.processed_reading
        self.update_display()
        if pr.reading.take_one_request and self.scan_running:
            log.debug("received a ProcessedReading in response to a TakeOneRequest")
            self.count = self.count + 1
            tor = pr.reading.take_one_request
            if tor.auto_raman_request:
                # Need another if statement to clarify when the autoraman is actually done?               
                log.debug("received a ProcessedReading in response to an AutoRamanRequest")
                # Check the direction to move and move
                log.debug(f"pr position_x: {self.position_x}, pr max_x: {self.max_x}")
                log.debug(f"pr position_y: {self.position_y}, pr max_y: {self.max_y}")
                if self.position_x < self.max_x:
                    self.target_x = self.position_x + self.center_distance
                    self.target_y = self.position_y   
                    log.debug(f" X Movement target_x: {self.target_x}, target_y: {self.target_y}")
                    self.scan_running = False
                    log.debug(f" X Movement Moving to location: X = {self.target_x}; y = {self.target_y}")
                    #self.move_to_target()
                    self.mapper.x.move_absolute_mm(self.target_x)
                    self.mapper.y.move_absolute_mm(self.target_y)
                    self.position_x = self.target_x
                    self.position_y = self.target_y
                    self.run_mapping()
                
                # Update this with the working code eventually
                elif self.position_x == self.max_x and self.position_y > self.max_y:
                    # Moving down a row                    
                    self.target_x = self.cell_1_x
                    self.target_y = self.position_y - self.center_distance
                    log.debug(f" X Movement target_x: {self.target_x}, target_y: {self.target_y}")
                    self.scan_running = False
                    #while not self.arf.running:
                    log.debug(f"Y Movement Moving to location: X = {self.target_x}; y = {self.target_y}")
                    #self.move_to_target()
                    self.mapper.x.move_absolute_mm(self.target_x)
                    self.mapper.y.move_absolute_mm(self.target_y)
                    self.position_x = self.target_x
                    self.position_y = self.target_y
                    self.run_mapping()
                
                else:
                    self.scan_running = False
                    self.mapper.x.move_absolute_mm(self.cell_1_x)
                    self.mapper.y.move_absolute_mm(self.cell_1_y)
                    log.debug("Sample Scanning Complete")
                    self.ctl.marquee.info("Sample Scanning Complete")
            

# This updates the current position values to 0,0.  Moving +30 on X will move 30 based on this new 0 position
    #def zero_position(self):
        # tell mapper
        #self.mapper.x.set_position(0)
        #self.mapper.y.set_position(0)
        # update internal variables
        #self.position_x = 0.0
        #self.position_y = 0.0
        #self.update_display()

# Moving positive on the Y-axis based on the current value of step_size
    def step_forward(self):            
        self.mapper.y.move_relative_um(self.step_size)
        # update internal variables
        self.position_y += (self.step_size / 1000)
        self.update_display()
        
# Moving negative on the Y-axis based on the current value of step_size
    def step_back(self):            
        self.mapper.y.move_relative_um(-self.step_size)
        # update internal variables
        self.position_y -= (self.step_size / 1000)
        self.update_display()

# Moving positive on the X-axis based on the current value of step_size 
    def step_left(self):            
        self.mapper.x.move_relative_um(-self.step_size)
        # update internal variables
        self.position_x -= (self.step_size / 1000)
        self.update_display()

# Moving negative on the X-axis based on the current value of step_size   
    def step_right(self):            
        self.mapper.x.move_relative_um(self.step_size)
        # update internal variables
        self.position_x += (self.step_size / 1000)
        self.update_display()

# Moves to the specific position of the cell indicated
    def move_to_target(self):
        # This is used specifically for the Row/Column movement
        self.target_y = self.get_widget_from_name("Row Value:").value()
        self.target_x = self.get_widget_from_name("Column Value:").value()
        self.row_value = self.target_y
        self.column_value = self.target_x
        
        # Mathing our way to the mm value of the cell location
        self.target_x = self.cell_1_x + ((self.target_x - 1) * self.center_distance)
        self.target_y = self.cell_1_y - ((self.target_y - 1) * self.center_distance)
        log.debug(f"Moving to Row {self.row_value}")
        log.debug(f"Moving to Column {self.column_value}")
        log.debug(f"Current move to mm x {self.target_x}")
        log.debug(f"Current move to mm y {self.target_y}")
        self.mapper.x.move_absolute_mm(self.target_x)
        self.mapper.y.move_absolute_mm(self.target_y)
            
        self.position_x = self.target_x
        self.position_y = self.target_y
        
    def set_cell_1(self):
        self.cell_1_x = self.position_x
        self.cell_1_y = self.position_y



# Moves the stage to the true home, 0,0, of the rails/stepper motors and updates the position
    def home_mapper(self):
        # tell mapper
        self.mapper.x.find_home_position()  # this blocks, so we do not need to wait
        # previous statement doesn't seem to be true 100% of the time
        # occassionally the X-axis will home and the Y-axis will start but not complete
        # the wait seems to fix this issue
        time.sleep(0.1) 
        self.mapper.y.find_home_position()
        # update internal variables
        #self.position_x = 0.0
        #self.position_y = 0.0
        #self.update_display()
        

    def update_display(self):
        # update position displays
        widget = self.get_widget_from_name("X Position (mm)")
        
        if widget is not None:        
            self.get_widget_from_name("X Position (mm)").setText(f"{self.position_x}")
            log.debug(f"Current X-axis position: {self.position_x}")
            self.get_widget_from_name("Y Position (mm)").setText(f"{self.position_y}")
            log.debug(f"Current Y-axis position: {self.position_y}")
            
    def take_auto_raman(self):
        #if self.position_y == self.cell_1_y and self.position_x <= self.cell_1_x + (self.center_distance * 3):            
        #self.update_display()
        if self.position_y >= self.max_y and self.position_x <= self.max_x:
            log.debug(f"Current x: {self.position_x}; Current y: {self.position_y}")
            log.debug("Taking Auto-Raman Sample")
            self.arf.measure_callback()
            #AutoRamanFeature.measure_callback(self.ctl)
            
    def run_mapping(self):
        # The mapper should have been centered on cell 1 before starting
        #log.debug(f"self.running: {self.arf.running}")
        if self.count < 1:
            self.max_x = self.cell_1_x + (self.center_distance * 3)
            self.max_y = (self.cell_1_y - (self.center_distance * 26)) #This may need to be updated to allow for less rows
            #self.max_y = (self.cell_1_y - (self.center_distance * 23))
            log.debug(f"max_x: {self.max_x}; max_y: {self.max_y}")
            self.mapper.x.move_absolute_mm(self.cell_1_x)
            self.mapper.y.move_absolute_mm(self.cell_1_y)
        
        self.scan_running = True       
        
        self.take_auto_raman()
    
    
        

    ############################################################################
    # Plugin Activity
    ############################################################################
        

    def update_variables(self):
        # update all input variables
        self.step_size = self.get_widget_from_name("Step Size (um)").value()
        #self.target_x = self.get_widget_from_name("X Target (mm)").value()
        #self.target_y = self.get_widget_from_name("Y Target (mm)").value()
        self.target_y = self.get_widget_from_name("Row Value:").value()
        self.target_x = self.get_widget_from_name("Column Value:").value()
        log.debug(f"Update Variables Current target_y: {self.target_y}")
        log.debug(f"Update Variables Current target_x: {self.target_x}")

    def disconnect(self):
        #self.home_mapper()
        self.mapper.y.find_home_position()
        self.mapper.x.find_home_position()
        self.mapper.disconnect()
        super().disconnect()
        
    
    
"""
Cell Locations:

::Back of tray::

Cells: 1, 2, 3, 4
XXXX  
XXXX
 XX
 
XXXX
 XXX
XXXX
XXXX
 XX
 
XXXX
 XX
 
XXXX
XXXX
 XXX
XXXX
 XX
 
XXXX
XXXX
 XXX
XXXX
 XX

XXXX
XXXX
 XXX
XXXX
 XX 

XXXX
XXXX

::Front of Tray::
::Motors::
"""    
