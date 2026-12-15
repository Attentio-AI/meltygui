"""RAMP-UA Inspector: the interactive control panel of an OpenCL epidemic microsimulation.

Ported from https://github.com/Urban-Analytics/RAMP-UA at ae5f26d, microsim/opencl/ramp/inspector.py,
summary.py and style.py.
Copyright (c) 2020 Urban-Analytics. MIT licence: the text is in the LICENSE beside this file.
"""
import copy
import enum
import math

import numpy as np

import meltygui_imgui as imgui

TITLE = "Ramp UA"
SIZE = (2560, 1440)         # run.py opens the inspector at 2560 x 1440
STATE = {
    "show_parameters": True,        # the Parameter Editor window (Show / Hide Parameters)
    "show_saveas": False,           # the Save Snapshot As... window
    "simulation_active": False,     # Start / Stop
    "do_lockdown": True,
    "show_grid": True,
    "show_points": True,
    "show_lines": False,
    "point_size": 2,
    "font_scale": 0.5,              # the 56 px font is drawn at this scale
    "day": 162,                     # the simulator's day: the time series are drawn up to it
    "snapshots": 5,                 # how many snapshot files the snapshot folder holds
    "selected_snapshot": 0,
    "saveas_file": "devon.npz",
    "symptomatic_multiplier": 0.1,
    "device": "GeForce RTX 2070 SUPER",
}

FONTS = {"mono": ("mono", 56)}      # RobotoMono at 56 px in the original
FONT = {}

# ---- stand-ins
# What the application gets from outside, as fixed sample data.


class DiseaseStatus(enum.Enum):
    Susceptible = 0
    Exposed = 1
    Presymptomatic = 2
    Asymptomatic = 3
    Symptomatic = 4
    Recovered = 5
    Dead = 6

    def __str__(self):
        return str(self.name.lower())


class Activity(enum.Enum):
    Home = 0
    Retail = 1
    PrimarySchool = 2
    SecondarySchool = 3
    Work = 4


class Params:
    """The simulator's parameters (params.py), with the defaults it ships."""

    def __init__(self):
        self.symptomatic_multiplier = 0.1
        self.exposed_scale = 2.82
        self.exposed_shape = 3.99
        self.presymptomatic_scale = 2.45
        self.presymptomatic_shape = 7.79
        self.infection_log_scale = 0.17
        self.infection_mode = 8.0
        self.lockdown_multiplier = 1.0
        self.place_hazard_multipliers = np.array([0.00655] * 5, dtype=np.float32)
        self.individual_hazard_multipliers = np.array([1.0, 0.25, 1.0], dtype=np.float32)
        self.mortality_probs = np.array([0.00, 0.0001, 0.0001, 0.0002, 0.0003, 0.0004, 0.0006, 0.0010, 0.0016,
                                         0.0024, 0.0038, 0.0060, 0.0094, 0.0147, 0.0231, 0.0361, 0.0566, 0.0886,
                                         0.1737], dtype=np.float32)

    def asarray(self):
        return np.concatenate([np.array([self.symptomatic_multiplier, self.exposed_scale, self.exposed_shape,
                                         self.presymptomatic_scale, self.presymptomatic_shape,
                                         self.infection_log_scale, self.infection_mode, self.lockdown_multiplier],
                                        dtype=np.float32),
                               self.place_hazard_multipliers, self.individual_hazard_multipliers,
                               self.mortality_probs])

    @classmethod
    def fromarray(cls, params_array):
        p = cls()
        (p.symptomatic_multiplier, p.exposed_scale, p.exposed_shape, p.presymptomatic_scale,
         p.presymptomatic_shape, p.infection_log_scale, p.infection_mode, p.lockdown_multiplier) = params_array[0:8]
        p.place_hazard_multipliers = params_array[8:13]
        p.individual_hazard_multipliers = params_array[13:16]
        p.mortality_probs = params_array[16:35]
        return p

    def set_lockdown_multiplier(self, lockdown_multipliers, timestep):
        self.lockdown_multiplier = lockdown_multipliers[np.minimum(lockdown_multipliers.shape[0] - 1, timestep)]


def latlon_to_km(locations, lat, lon):
    """projections.py: lat / lon pairs to km east and north of lat, lon."""
    dlat = 110.574
    dlon = 111.320 * math.cos(lat * math.pi / 180.0)
    reproj_locs = np.empty_like(locations)
    reproj_locs[0::2] = (locations[1::2] - lon) * dlon
    reproj_locs[1::2] = (locations[0::2] - lat) * dlat
    return reproj_locs


def _noise(i, k):
    """A fixed value in [0, 1) for place i and stream k."""
    return (math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1.0


# Towns of Devon: lat, lon, spread in degrees, share of the places
TOWNS = [(50.7184, -3.5339, 0.035, 0.34), (50.3755, -4.1427, 0.022, 0.20), (50.4619, -3.5253, 0.012, 0.09),
         (50.6190, -3.4137, 0.008, 0.06), (50.5290, -3.6080, 0.008, 0.05), (51.0809, -4.0580, 0.010, 0.06),
         (50.9030, -3.4910, 0.007, 0.04), (50.7390, -4.0040, 0.006, 0.03), (50.7930, -3.6510, 0.012, 0.03),
         (50.4310, -3.6860, 0.006, 0.03), (50.6800, -3.2400, 0.006, 0.03), (50.5480, -3.4960, 0.006, 0.04)]
NPLACES = 4000
NPEOPLE = 900
NSLOTS = 16


def _places():
    coords = np.empty(2 * NPLACES, dtype=np.float32)
    hazards = np.zeros(NPLACES, dtype=np.uint32)
    i = 0
    for t, (lat, lon, spread, share) in enumerate(TOWNS):
        count = int(NPLACES * share) if t else NPLACES - sum(int(NPLACES * town[3]) for town in TOWNS[1:])
        for _ in range(count):
            r = spread * math.sqrt(-2.0 * math.log(1.0 - 0.999 * _noise(i, 1)))
            a = 2.0 * math.pi * _noise(i, 2)
            coords[2 * i] = lat + r * math.sin(a) * 0.7
            coords[2 * i + 1] = lon + r * math.cos(a)
            hazards[i] = 1 + int(_noise(i, 3) * 40) if _noise(i, 4) < 0.07 else 0
            i += 1
    return coords, hazards


def _curves(days=365, population=790000.0):
    """Counts of people in each disease status for every day: a stand-in run of the model."""
    s, e, p, a, y, r, d = population - 40.0, 40.0, 0.0, 0.0, 0.0, 0.0, 0.0
    out = [np.zeros(days, np.float32) for _ in DiseaseStatus]
    for t in range(days):
        beta = 0.42 * (0.45 if 24 <= t < 90 else 1.0)
        new = beta * s * (p + 0.25 * a + y) / population
        s, e, p, a, y, r, d = (s - new, e + new - e / 2.8, p + 0.7 * e / 2.8 - p / 2.4, a + 0.3 * e / 2.8 - a / 7.0,
                               y + p / 2.4 - y / 8.0, r + a / 7.0 + 0.992 * y / 8.0, d + 0.008 * y / 8.0)
        for k, v in enumerate((s, e, p, a, y, r, d)):
            out[k][t] = v
    return out


PLACE_COORDS, PLACE_HAZARDS = _places()
CURVES = _curves()
SNAPSHOT_FILES = ["devon.npz", "devon_lockdown.npz", "devon_day30.npz", "west_yorkshire_small.npz",
                  "test_snapshot.npz", "devon_healthier.npz", "devon_seed_7.npz", "cache.npz"]


class Buffers:
    def __init__(self, time):
        self.params = Params().asarray()
        self.place_coords = PLACE_COORDS.copy()
        self.place_hazards = PLACE_HAZARDS.copy()
        ids = np.arange(NPEOPLE * NSLOTS, dtype=np.uint32)
        self.people_place_ids = ((ids * 2654435761) % NPLACES).astype(np.uint32)
        self.people_statuses = np.zeros(NPEOPLE, dtype=np.uint32)


class Snapshot:
    """snapshot.py: the model's arrays, as they come from a .npz file."""

    def __init__(self, name, time):
        self.name = name
        self.nplaces = NPLACES
        self.npeople = NPEOPLE
        self.nslots = NSLOTS
        self.time = time
        self.area_codes = np.array(["E02004152"] * NPEOPLE)
        self.lockdown_multipliers = np.linspace(1.0, 0.35, 120).astype(np.float32)
        self.buffers = Buffers(time)

    @classmethod
    def load_full_snapshot(cls, path):
        return cls(path.split("/")[-1][:-4], 0)

    def save(self, path):
        pass


class Simulator:
    """simulator.py: the OpenCL device that runs the model."""

    def __init__(self, snapshot):
        self.nplaces = snapshot.nplaces
        self.npeople = snapshot.npeople
        self.time = snapshot.time
        self.device = "GeForce RTX 2070 SUPER"

    def device_name(self):
        return self.device

    def platform_name(self):
        return "NVIDIA CUDA"

    def upload_all(self, buffers):
        pass

    def download_all(self, buffers):
        pass

    def upload(self, name, data):
        pass

    def download(self, name, data):
        pass

    def step(self):
        self.time += 1


class os:
    """The snapshot folder: os.listdir as the inspector calls it."""
    files = SNAPSHOT_FILES

    @staticmethod
    def listdir(path):
        return list(os.files)


# ---- original
# The application's interface code, as published.

def set_styles(style):
    """Applies the styling for the imgui UI."""
    style.window_rounding = 0
    style.child_rounding = 0
    style.frame_rounding = 0
    style.scrollbar_rounding = 0
    style.grab_rounding = 0
    style.window_padding = [14, 14]
    style.window_border_size = 0
    style.window_title_align = [0.03, 0.5]
    style.frame_padding = [5, 2]
    style.item_spacing = [10, 10]

    colors = style.colors
    colors[2] = [0.102, 0.102, 0.102, 1.0] # Window BG
    colors[7] = [0.202, 0.202, 0.202, 1.0] # Frame BG
    colors[8] = [0.102, 0.102, 0.102, 1.0] # Frame BG Hover
    colors[9] = [0.102, 0.102, 0.102, 1.0] # Frame BG Active
    colors[10] = [0.05, 0.05, 0.05, 1.0] # Title Bar
    colors[11] = [0.05, 0.05, 0.05, 1.0] # Title Bar Active
    colors[18] = [1.0, 0.231, 0.211, 1.0] # Start Accent
    colors[19] = [1.0, 0.231, 0.211, 1.0] # Start Accent
    colors[20] = [1.0, 0.231, 0.211, 1.0] # Start Accent
    colors[21] = [1.0, 0.231, 0.211, 1.0] # Button
    colors[22] = [1.0*0.6, 0.231*0.6, 0.211*0.6, 1.0] # Button Hover
    colors[23] = [1.0, 0.231, 0.211, 1.0] # Start Accent
    colors[24] = [1.0, 0.231, 0.211, 1.0] # Start Accent
    colors[25] = [1.0, 0.231, 0.211, 1.0] # Start Accent
    colors[26] = [1.0, 0.231, 0.211, 1.0] # Start Accent


class Summary:
    """
    Class to hold the aggregate timeseries data for the simulation.
    Stores and visualises time series of counts of each disease status.
    """

    def __init__(self, snapshot, store_detailed_counts=False, max_time=365):
        """
        Create a summary with memory pre-allocated for max_time days.

        Parameters
        ----------
            snapshot: Snapshot
                snapshot data for the simulation, required for ages and area codes
            store_detailed_counts : bool
                whether to store aggregate counts for ages and area codes. **WARNING**: this causes a significant
                reduction in performance.
            max_time : int
                number of timesteps
        """

        self.max_time = max_time
        self.store_detailed_counts = store_detailed_counts

        # create empty arrays to hold total counts
        self.total_counts = [np.zeros(max_time, np.float32) for _ in range(len(DiseaseStatus))]

        if store_detailed_counts:
            # process age data into buckets
            ages = snapshot.buffers.people_ages
            age_thresholds = np.array([4, 12, 18, 24, 30, 65, 80, 200])
            age_bins = np.digitize(ages, age_thresholds)
            self.age_thresholds = age_thresholds

            # get integer ids for area code strings
            self.unique_area_codes = np.unique(snapshot.area_codes)

            self.area_code_id_lookup = {area_code: i for (i, area_code) in enumerate(self.unique_area_codes)}
            area_ids = np.array([self.area_code_id_lookup[area_code] for area_code in snapshot.area_codes],
                                dtype=np.uint32)

            self.individuals_df = pd.DataFrame({'status': np.zeros(snapshot.npeople),
                                                'age_bin': age_bins,
                                                'area_id': area_ids,
                                                })

            # create empty dicts to hold age and area counts
            # (use the string representation of the disease, e.g. DiseaseStatus.Exposed = 'exposed')

            self.age_counts = {str(d): np.zeros((len(age_thresholds), max_time)) for d in DiseaseStatus}
            self.area_counts = {str(d): np.zeros((len(self.unique_area_codes), max_time)) for d in DiseaseStatus}

        # fill arrays up to current time with constant values
        for i in range(snapshot.time):
            self.update(i, snapshot.buffers.people_statuses)

    def get_df_columns(self):
        return [f"Day{i}" for i in range(self.max_time)]

    def get_age_dataframes(self):
        columns = self.get_df_columns()
        age_counts_dict = {}
        for status, age_count_array in self.age_counts.items():
            age_counts_dict[status] = pd.DataFrame.from_records(age_count_array, columns=columns)
        return age_counts_dict

    def get_area_dataframes(self):
        columns = self.get_df_columns()
        area_counts_dict = {}
        for status, area_count_array in self.area_counts.items():
            area_counts_dict[status] = pd.DataFrame.from_records(area_count_array, columns=columns,
                                                                 index=self.unique_area_codes)
        return area_counts_dict

    def update(self, time, statuses):
        """Given an array of status enums, compute and save counts."""
        current_time = np.minimum(time, self.max_time-1)

        # store total counts by status
        unique_statuses, counts = np.unique(statuses, return_counts=True)
        for status, count in zip(unique_statuses, counts):
            self.total_counts[status][current_time] = np.float32(count)

        if self.store_detailed_counts:
            # update dataframe with new statuses
            self.individuals_df['status'] = statuses

            # store age counts
            for (age_bin, status), count in self.individuals_df.groupby(["age_bin", "status"]).size().iteritems():
                self.age_counts[DiseaseStatus(status).name.lower()][age_bin][current_time] = np.float32(count)

            # store area counts
            for (area_id, status), count in self.individuals_df.groupby(["area_id", "status"]).size().iteritems():
                self.area_counts[DiseaseStatus(status).name.lower()][area_id][current_time] = np.float32(count)

    def draw_plots(self, time, size):
        """Given current time and graph size, draw the imgui plots."""
        opts = {"graph_size": size, "scale_min": 0.0, "values_count": np.minimum(time, self.max_time-1)}
        imgui.plot_lines("", self.total_counts[0], overlay_text="\nSusceptible", **opts)
        imgui.plot_lines("", self.total_counts[1], overlay_text="\nExposed", **opts)
        imgui.plot_lines("", self.total_counts[2], overlay_text="\nPresymptomatic", **opts)
        imgui.plot_lines("", self.total_counts[3], overlay_text="\nAsymptomatic", **opts)
        imgui.plot_lines("", self.total_counts[4], overlay_text="\nSymptomatic", **opts)
        imgui.plot_lines("", self.total_counts[5], overlay_text="\nRecovered", **opts)
        imgui.plot_lines("", self.total_counts[6], overlay_text="\nDead", **opts)

    def print_counts(self, time):
        """Print out the counts at time to stdout."""
        print(f"\tSusceptible: {int(self.total_counts[0][time])}")
        print(f"\tExposed: {int(self.total_counts[1][time])}")
        print(f"\tPresymptomatic: {int(self.total_counts[2][time])}")
        print(f"\tAsymptomatic: {int(self.total_counts[3][time])}")
        print(f"\tSymptomatic: {int(self.total_counts[4][time])}")
        print(f"\tRecovered: {int(self.total_counts[5][time])}")
        print(f"\tDead: {int(self.total_counts[6][time])}")


default_flags = imgui.WINDOW_NO_RESIZE | imgui.WINDOW_NO_MOVE | imgui.WINDOW_NO_COLLAPSE


class Inspector:
    """User Interface: manager for all user input and rendering for the application."""

    def __init__(self, simulator, snapshot, nlines, window_name, width, height,
                 font_path="microsim/opencl/fonts/RobotoMono.ttf"):
        """Create the window, imgui renderer, and all background renderers.

        Args:
            nplaces: Number of places being simulated.
            npeople: Number of people being simulated.
            nlines: Number of connection lines to draw per person (recommend low, must be < nslots).
            window_name: The name to display on the application window.
            width: Initial width of the window in screen coordinates.
            height: Initial height of the window in screen coordinates.
            font_path: Path the the .ttf file to use for text in imgui.
        """
        nplaces = simulator.nplaces
        npeople = simulator.npeople
        device = simulator.device_name()
        platform = simulator.platform_name()

        font = FONT.get("mono")

        # Initialise Camera position
        position = np.array([0.0, 0.0, 0.05], dtype=np.float32)

        # Imgui styling
        style = imgui.get_style()
        set_styles(style)

        # Make a guess on font size
        font_scale = 0.5
        self.update_font_scale(font_scale)

        self.simulator = simulator
        self.snapshot = snapshot
        self.initial_state_snapshot = copy.deepcopy(snapshot)
        self.params = Params.fromarray(snapshot.buffers.params)
        self.nplaces = nplaces
        self.npeople = npeople
        self.nlines = nlines
        self.width = width
        self.height = height
        self.platform = platform
        self.device = device
        self.first = True
        self.font = font
        self.font_scale = font_scale

        self.simulation_active = False
        self.do_lockdown = False
        self.point_size = 2.0
        self.show_grid = True
        self.show_points = True
        self.show_lines = False
        self.show_parameters = False
        self.show_saveas = False
        self.spacing = 40.0
        self.move_sensitivity = 10.0
        self.zoom_multiplier = 1.01
        self.position = position
        self.snapshot_dir = "microsim/opencl/snapshots"
        self.snapshots = [f for f in os.listdir(self.snapshot_dir) if f.endswith(".npz")]
        self.current_snapshot = self.snapshots.index(f"{snapshot.name}.npz")
        self.selected_snapshot = self.current_snapshot
        self.saveas_file = self.snapshots[self.current_snapshot]
        self.summary = Summary(snapshot, store_detailed_counts=False)

        self.upload_hazards(self.snapshot.buffers.place_hazards)
        self.upload_locations(self.snapshot.buffers.place_coords)
        self.upload_links(self.snapshot.buffers.people_place_ids)

    def upload_locations(self, locations, lat=50.7184, lon=-3.5339):
        """Reprojects the lat lons around the provided one and uploads them to OpenGL.

        Args:
            locations: A numpy array of 2 * nplaces float32 lat/lons.
            lat: The latitude to transform the coordinates around.
            lon: The longitude to transform the coordinates around.
        """
        self.locations_vbo = latlon_to_km(locations, lat, lon)

    def upload_hazards(self, hazards):
        """Transfers the contents of hazards to the hazards vertex buffer.

        Args:
            hazards: A numpy array of nplaces uint32 hazards.
        """
        self.hazards_vbo = hazards

    def upload_links(self, place_ids):
        """Transforms the 1D place_ids buffer into a 1d element buffer and uploads it.

        Args:
            place_ids: A numpy array of npeople*nslots uint32 place IDs.
        """
        place_mat = np.reshape(place_ids, (self.npeople, int(place_ids.size / self.npeople)))
        place_mat = place_mat[:, 0:self.nlines]
        starts = np.repeat(place_mat[:, 0], self.nlines)
        ends = place_mat.flatten()
        links = np.empty(2*self.npeople*self.nlines, dtype=np.uint32)
        links[0::2] = starts
        links[1::2] = ends
        self.links_ebo = links

    def update_font_scale(self, font_scale):
        """Updates the imgui font scale, starts out at 0.5"""
        imgui.get_io().font_global_scale = font_scale

    def draw_grid(self):
        """Draws a full screen quad with a grid in the pixel shader."""
        viewport = np.array([self.width, self.height], dtype=np.float32)  # Viewport size
        position = self.position[0:2]  # Position in km from origin
        scale = self.position[2]  # Scale in km per pixel
        if self.width * scale / self.spacing > 60.0:
            self.spacing *= 2.0
        elif self.width * scale / self.spacing < 30.0:
            self.spacing /= 2.0
        spacing = self.spacing

        paint_grid(viewport, position, spacing, scale)

    def draw_points(self):
        """Draws a point for each location colored by its hazard."""
        viewport = np.array([self.width, self.height], dtype=np.float32) # Viewport size
        position = self.position[0:2] # Position in km from origin
        scale = self.position[2] # Scale in km per pixel

        paint_points(self, viewport, position, scale, 1.0)

    def draw_lines(self):
        """Draws a line between each connected location colored by hazards."""
        viewport = np.array([self.width, self.height], dtype=np.float32) # Viewport size
        position = self.position[0:2] # Position in km from origin
        scale = self.position[2] # Scale in km per pixel

        paint_lines(self, viewport, position, scale, 0.01)

    def draw_platform_window(self, width, height):
        imgui.set_next_window_size(width / 6, height / 4)
        imgui.set_next_window_position(width*5/6, 0)

        imgui.begin("Information", flags=default_flags)
        imgui.text(f"Platform:\n\t{self.platform}")
        imgui.text(f"Device: \n\t{self.device}")
        imgui.text(f"Snapshot:\n\t{self.snapshots[self.current_snapshot]}")
        imgui.text(f"Day:\n\t{self.simulator.time}")
        imgui.end()

    def draw_controls_window(self, width, height):
        imgui.set_next_window_size(width / 6, height / 4)
        imgui.set_next_window_position(width*5/6, height * 1/4)

        imgui.begin("Controls", flags=default_flags)
        imgui.text("WASD to move around")
        imgui.text("Arrow Up/Down to zoom in/out")
        imgui.text("1-6 to change point size")
        if imgui.button("Stop" if self.simulation_active else "Start"):
            self.simulation_active = not self.simulation_active
        if imgui.button("Step"):
            self.update_sim()
        if imgui.button("Rollback"):
            # reset snapshot to the initial state when the inspector was created
            self.snapshot = copy.deepcopy(self.initial_state_snapshot)
            self.simulator.upload_all(self.snapshot.buffers)
            self.simulator.time = self.snapshot.time
        _, self.do_lockdown = imgui.checkbox("Lockdown", self.do_lockdown)
        if imgui.button("Hide Parameters" if self.show_parameters else "Show Parameters"):
            self.show_parameters = not self.show_parameters
        imgui.end()

    def draw_layers_window(self, width, height):
        imgui.set_next_window_size(width / 6, height / 4)
        imgui.set_next_window_position(width*5/6, height * 2/4)
        imgui.begin("Layers", flags=default_flags)
        _, self.show_grid = imgui.checkbox("Show Grid", self.show_grid)
        _, self.show_points = imgui.checkbox("Show Places", self.show_points)
        _, self.show_lines = imgui.checkbox("Show Connections", self.show_lines)
        _, self.point_size = imgui.slider_int("Point Size", self.point_size, min_value=1, max_value=6)
        clicked, self.font_scale = imgui.slider_float("Font Scale", self.font_scale, 0.1, 0.9, "%.1f")
        if clicked:
            self.update_font_scale(self.font_scale)
        imgui.end()

    def draw_snapshots_window(self, width, height):
        imgui.set_next_window_size(width / 6, height / 4)
        imgui.set_next_window_position(width*5/6, height * 3/4)
        imgui.begin("Snapshots", flags=default_flags)
        clicked, self.selected_snapshot = imgui.listbox("", self.selected_snapshot, self.snapshots)
        if imgui.button("Load Selected"):
            self.snapshot = Snapshot.load_full_snapshot(f"snapshots/{self.snapshots[self.selected_snapshot]}")
            self.simulator.upload_all(self.snapshot.buffers)
            self.simulator.time = self.snapshot.time
            self.upload_hazards(self.snapshot.buffers.place_hazards)
            self.upload_locations(self.snapshot.buffers.place_coords)
            self.upload_links(self.snapshot.buffers.people_place_ids)
            self.current_snapshot = self.selected_snapshot
        if imgui.button("Save"):
            self.simulator.download_all(self.snapshot.buffers)
            self.snapshot.time = self.simulator.time
            self.snapshot.save(f"snapshots/{self.snapshots[self.current_snapshot]}")
        if imgui.button("Save As..."):
            self.show_saveas = True
        imgui.end()

    def draw_timeseries_window(self, width, height):
        imgui.set_next_window_size(width / 10, height)
        imgui.set_next_window_position(0, 0)
        imgui.begin("Time Series", flags=default_flags)
        graph_size = [width/11, height / 7.5]
        self.summary.draw_plots(self.simulator.time, graph_size)
        imgui.end()

    def draw_saveas_window(self, width, height):
        imgui.set_next_window_size(width * 2 / 8, height / 8)
        imgui.begin("Save Snapshot As...", flags=imgui.WINDOW_NO_RESIZE)
        _, self.saveas_file = imgui.input_text("Filename", self.saveas_file, 256)
        if imgui.button("Save"):
            self.simulator.download_all(self.snapshot.buffers)
            self.snapshot.time = self.simulator.time
            self.snapshot.save(f"snapshots/{self.saveas_file}")
            self.snapshots = [f for f in os.listdir("snapshots") if f.endswith(".npz")]
            self.current_snapshot = self.snapshots.index(self.saveas_file)
            self.selected_snapshot = self.current_snapshot
            self.show_saveas = False
        imgui.end()

    def draw_parameters_window(self):
        """UI window with sliders for changing parameter values."""
        imgui.begin("Parameter Editor")

        imgui.text("Behaviour Change")

        _, self.params.symptomatic_multiplier = imgui.slider_float(
            "Symptomatic Multiplier", self.params.symptomatic_multiplier, 0.0, 1.0)

        imgui.text("Duration Distributions")

        _, self.params.exposed_scale = imgui.slider_float(
            "Exposed Weibull Scale", self.params.exposed_scale, 1.0, 10.0)
        _, self.params.exposed_shape = imgui.slider_float(
            "Exposed Weibull Shape", self.params.exposed_shape, 0.0, 10.0)
        _, self.params.presymptomatic_scale = imgui.slider_float(
            "Presymptomatic Weibull Scale", self.params.presymptomatic_scale, 0.0, 10.0)
        _, self.params.presymptomatic_shape = imgui.slider_float(
            "Presymptomatic Weibull Shape", self.params.presymptomatic_shape, 0.0, 10.0)
        _, self.params.infection_log_scale = imgui.slider_float(
            "Infection Log-normal Scale", self.params.infection_log_scale, 0.0, 5.0)
        _, self.params.infection_mode = imgui.slider_float(
            "Infection Log-normal Mode", self.params.infection_mode, 0.0, 20.0)

        imgui.text("Activity Hazard Multipliers")

        for i, activity in enumerate(list(Activity)):
            _, self.params.place_hazard_multipliers[i] = imgui.slider_float(
                activity.name, self.params.place_hazard_multipliers[i], 0.0, 1.0, "%.4f")

        imgui.text("Mortality Probabilities by Age")

        _, self.params.mortality_probs[0] = imgui.slider_float(
            "0 to 4", self.params.mortality_probs[0], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[1] = imgui.slider_float(
            "5 to 9", self.params.mortality_probs[1], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[2] = imgui.slider_float(
            "10 to 14", self.params.mortality_probs[2], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[3] = imgui.slider_float(
            "15 to 19", self.params.mortality_probs[3], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[4] = imgui.slider_float(
            "20 to 24", self.params.mortality_probs[4], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[5] = imgui.slider_float(
            "25 to 29", self.params.mortality_probs[5], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[6] = imgui.slider_float(
            "30 to 34", self.params.mortality_probs[6], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[7] = imgui.slider_float(
            "35 to 39", self.params.mortality_probs[7], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[8] = imgui.slider_float(
            "40 to 44", self.params.mortality_probs[8], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[9] = imgui.slider_float(
            "45 to 49", self.params.mortality_probs[9], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[10] = imgui.slider_float(
            "50 to 54", self.params.mortality_probs[10], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[11] = imgui.slider_float(
            "55 to 59", self.params.mortality_probs[11], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[12] = imgui.slider_float(
            "60 to 64", self.params.mortality_probs[12], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[13] = imgui.slider_float(
            "65 to 69", self.params.mortality_probs[13], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[14] = imgui.slider_float(
            "70 to 74", self.params.mortality_probs[14], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[15] = imgui.slider_float(
            "75 to 79", self.params.mortality_probs[15], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[16] = imgui.slider_float(
            "80 to 84", self.params.mortality_probs[16], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[17] = imgui.slider_float(
            "85 to 89", self.params.mortality_probs[17], 0.0, 1.0, "%.7f")
        _, self.params.mortality_probs[18] = imgui.slider_float(
            "90 and above", self.params.mortality_probs[18], 0.0, 1.0, "%.7f")

        if imgui.button("Reset to Defaults"):
            self.params = Params()

        imgui.end()

    def draw_imgui(self):
        """Draws the ImGui overlay."""
        # These must be used, not self.width, self.height which are framebuffer sizes.
        width, height = imgui.get_io().display_size

        self.draw_platform_window(width, height)
        self.draw_controls_window(width, height)
        self.draw_layers_window(width, height)
        self.draw_snapshots_window(width, height)
        self.draw_timeseries_window(width, height)

        if self.show_saveas:
            self.draw_saveas_window(width, height)

        if self.show_parameters:
            self.draw_parameters_window()

    def draw(self):
        """Renders the UI."""
        if self.show_grid:
            self.draw_grid()
        else:
            paint_clear(0.1, 0.1, 0.1, 1.0)
        if self.show_points:
            self.draw_points()
        if self.show_lines:
            self.draw_lines()
        self.draw_imgui()

    def update_sim(self):
        """Run a step of the simulation."""

        # Update the lockdown and upload params
        if self.do_lockdown:
            self.params.set_lockdown_multiplier(self.snapshot.lockdown_multipliers, self.simulator.time)
        else:
            self.params.lockdown_multiplier = 1.0  # NB: Multiplier of 1.0 has no effect
        self.simulator.upload("params", self.params.asarray())

        # Run one timestep of the model
        self.simulator.step()

        # Download hazard data from OpenCL to the host
        self.simulator.download("place_hazards", self.snapshot.buffers.place_hazards)

        # Upload hazard data from the host to OpenGL
        self.upload_hazards(self.snapshot.buffers.place_hazards)

        # Download status data from OpenCL to the host
        self.simulator.download("people_statuses", self.snapshot.buffers.people_statuses)

        # Compute summary statistics for hazards
        self.summary.update(self.simulator.time-1, self.snapshot.buffers.people_statuses)

    def update(self):
        """Update loop for running the simulation and updating/rendering the UI."""

        if self.simulation_active:
            self.update_sim()

        self.draw()

# ---- bridge
# The map is drawn by OpenGL shaders in the original (grid.frag, places.vert): these paint the same picture
# with the draw list of the window the screen is drawn in.

GRID_BACKGROUND = (0.1, 0.1, 0.1, 1.0)     # grid.frag colours
GRID_MAJOR = (0.35, 0.35, 0.0, 1.0)
GRID_MINOR = (0.3, 0.3, 0.3, 1.0)


def paint_clear(r, g, b, a):
    w, h = imgui.get_io().display_size
    imgui.get_window_draw_list().add_rect_filled(0, 0, w, h, imgui.get_color_u32_rgba(r, g, b, a))


def paint_grid(viewport, position, spacing, scale):
    """grid.frag: a minor line every `spacing` km, a major line every ten."""
    paint_clear(*GRID_BACKGROUND)
    draw_list = imgui.get_window_draw_list()
    w, h = float(viewport[0]), float(viewport[1])
    step = spacing / scale
    for axis in (0, 1):
        size = w if axis == 0 else h
        origin = size / 2.0 - float(position[axis]) / scale       # pixel of 0 km on this axis
        k = math.ceil(-origin / step)
        while origin + k * step <= size:
            p = origin + k * step
            col = imgui.get_color_u32_rgba(*(GRID_MAJOR if k % 10 == 0 else GRID_MINOR))
            if axis == 0:
                draw_list.add_line(p, 0, p, h, col)
            else:
                draw_list.add_line(0, h - p, w, h - p, col)
            k += 1


def _to_screen(viewport, position, scale, km):
    x = (km[0::2] - position[0]) / scale + viewport[0] / 2.0
    y = viewport[1] / 2.0 - (km[1::2] - position[1]) / scale
    return x, y


def paint_points(inspector, viewport, position, scale, alpha):
    """places.vert: white places, red where the hazard is not zero, point_size pixels square."""
    draw_list = imgui.get_window_draw_list()
    xs, ys = _to_screen(viewport, position, scale, inspector.locations_vbo)
    half = max(1.0, float(inspector.point_size)) / 2.0
    safe = imgui.get_color_u32_rgba(1.0, 1.0, 1.0, alpha)
    hot = imgui.get_color_u32_rgba(1.0, 0.0, 0.0, alpha)
    for x, y, hazard in zip(xs.tolist(), ys.tolist(), inspector.hazards_vbo.tolist()):
        draw_list.add_rect_filled(x - half, y - half, x + half, y + half, hot if hazard else safe)


def paint_lines(inspector, viewport, position, scale, alpha):
    """The links from each person's home to the places they visit, coloured like their ends."""
    draw_list = imgui.get_window_draw_list()
    xs, ys = _to_screen(viewport, position, scale, inspector.locations_vbo)
    hazards = inspector.hazards_vbo
    links = inspector.links_ebo
    for a, b in zip(links[0::2].tolist(), links[1::2].tolist()):
        col = imgui.get_color_u32_rgba(1.0, 0.0 if hazards[a] else 1.0, 0.0 if hazards[a] else 1.0, alpha)
        draw_list.add_line(float(xs[a]), float(ys[a]), float(xs[b]), float(ys[b]), col)


inspector = None
inspector_context = None


def _inspector():
    global inspector, inspector_context
    if inspector is None or inspector_context is not imgui.get_current_context():   # anew with each imgui context
        inspector_context = imgui.get_current_context()
        snapshot = Snapshot("devon", 0)
        simulator = Simulator(snapshot)
        inspector = Inspector(simulator, snapshot, 4, "Ramp UA", SIZE[0], SIZE[1])
        inspector.spacing = 2.5         # where draw_grid settles the grid at this zoom after four frames
        inspector.position[0] = -22.0   # the camera moved west with A, so Exeter sits right of the editor
    return inspector


def draw():
    app = _inspector()
    os.files = SNAPSHOT_FILES[:max(1, min(len(SNAPSHOT_FILES), int(STATE["snapshots"])))]
    app.snapshots = list(os.files)      # the folder always holds the snapshot that is loaded
    app.current_snapshot = 0
    app.selected_snapshot = max(0, min(len(app.snapshots) - 1, int(STATE["selected_snapshot"])))
    app.simulator.time = max(0, int(STATE["day"]))
    app.simulator.device = str(STATE["device"])
    app.device = app.simulator.device_name()
    app.summary.total_counts = CURVES
    app.show_parameters = bool(STATE["show_parameters"])
    app.show_saveas = bool(STATE["show_saveas"])
    app.simulation_active = bool(STATE["simulation_active"])
    app.do_lockdown = bool(STATE["do_lockdown"])
    app.show_grid = bool(STATE["show_grid"])
    app.show_points = bool(STATE["show_points"])
    app.show_lines = bool(STATE["show_lines"])
    app.point_size = max(1, min(6, int(STATE["point_size"])))
    app.font_scale = max(0.1, min(0.9, float(STATE["font_scale"])))
    app.saveas_file = str(STATE["saveas_file"])
    app.params.symptomatic_multiplier = max(0.0, min(1.0, float(STATE["symptomatic_multiplier"])))

    # the original sets its style and font scale once when it starts; the 13 px default font stands in
    # for the 56 px one at the same size where that was not loaded
    app.font = FONT.get("mono")
    set_styles(imgui.get_style())
    app.update_font_scale(app.font_scale if app.font is not None else app.font_scale * 56 / 13)

    # the two windows the original leaves to imgui.ini: beside the time series, clear of each other
    width, height = SIZE
    imgui.set_window_position_labeled("Parameter Editor", width / 10 + 24, 24, imgui.ALWAYS)
    imgui.set_window_size_named("Parameter Editor", 1040, height - 48, imgui.ALWAYS)
    imgui.set_window_position_labeled("Save Snapshot As...", width * 5 / 6 - width * 2 / 8 - 24,
                                      height - height / 8 - 24, imgui.ALWAYS)

    if app.font is not None:
        imgui.push_font(app.font)
    app.draw()                          # the original
    if app.font is not None:
        imgui.pop_font()

    STATE["show_parameters"] = app.show_parameters
    STATE["show_saveas"] = app.show_saveas
    STATE["simulation_active"] = app.simulation_active
    STATE["do_lockdown"] = app.do_lockdown
    STATE["show_grid"] = app.show_grid
    STATE["show_points"] = app.show_points
    STATE["show_lines"] = app.show_lines
    STATE["point_size"] = app.point_size
    STATE["font_scale"] = app.font_scale
    STATE["selected_snapshot"] = app.selected_snapshot
    STATE["saveas_file"] = app.saveas_file
    STATE["symptomatic_multiplier"] = float(app.params.symptomatic_multiplier)
