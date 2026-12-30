// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
var Ot={json_v1:0,hkdf_pin:1,icon_cache:2,multi_touch:3,camera_roi:4,two_way_audio:5,games:6},C={rpc_max_payload_bytes:16384,pin_min_digits:4,pin_max_digits:12,pin_session_key_bytes:32,alarms_panels_max:8,thermostats_max_records:32,locks_max_records:32,garages_max_records:16,vacuums_max_records:16,area_climates_max_records:16,home_hub_chunk_size:16,home_hub_max_chunks:12,hub_entity_name_max_bytes:32,hub_entity_state_max_bytes:24,broadcast_phrases_max_records:32,broadcast_phrase_max_bytes:64,cameras_max_records:64,cameras_chunk_size:12,cameras_max_chunks:8,camera_name_max_bytes:32,doorbell_reply_phrases_max_records:32,doorbell_reply_phrase_max_bytes:64,screensaver_camera_grid_max:4,remotes_max_records:64,remote_chunk_size:16,remote_max_chunks:8,remote_label_max_bytes:32,remote_text_max_bytes:120,forecast_max_records:5,forecast_cond_max_bytes:24,calendar_summary_max_records:5,calendar_summary_time_max_bytes:16,calendar_summary_title_max_bytes:48,calendar_summary_location_max_bytes:64,calendar_sources_max_records:8,calendar_source_label_max_bytes:32,calendar_locations_max_records:12,calendar_location_max_bytes:64,calendar_window_max_events:128,calendar_window_chunk_size:10,calendar_window_max_chunks:16,calendar_window_uid_max_bytes:96,calendar_window_title_max_bytes:64,calendar_window_location_max_bytes:64,calendar_window_desc_max_bytes:160,calendar_entity_id_max_bytes:128,world_clocks_max:4,clock_label_max_bytes:32,iana_zone_max_bytes:48,alarms_max:6,timers_max:6,dock_items_max:24,pinned_items_max:256,shortcuts_chunk_size:16,shortcuts_max_chunks:32,shortcut_label_max_chars:24,shortcut_value_text_max_bytes:24,pinned_page_title_max_chars:24,pinned_page_titles_max:32,pinned_grid_max_pages:32,pinned_grid_max_cols:4,pinned_grid_max_rows:3,lyrics_max_lines:128,lyrics_chunk_size:32,lyrics_max_chunks:16,lyrics_track_title_max_bytes:96,lyrics_track_artist_max_bytes:64,lyrics_line_max_bytes:200,alert_queue_max:8,notify_duration_min_s:2,notify_duration_max_s:60,notify_duration_default_s:8,notify_title_max_bytes:64,notify_message_max_bytes:160,icon_pack_chunk_size:16,icon_pack_max_bytes:1024,intercom_peers_max:32,intercom_peer_name_max_bytes:32,intercom_call_id_max_bytes:24},T={entity_id_max_len:128,area_id_max_len:64,device_text_max_len:256,system_cameras_max:128,system_remotes_max:128,remote_groups_max:128,remote_group_remotes_max:64,remote_group_name_max_len:64,volume_overrides_max:128,broadcast_speakers_max:128,area_pinned_entities_max:24,custom_colors_max:24,custom_color_name_max_len:48,ignored_discovered_max:100,backup_scanner_offsets_max:256,backup_areas_max:256,backup_device_groups_max:128,device_group_id_max_len:48,device_group_name_max_len:64,device_group_desc_max_len:200,photo_library_max:500,photo_pool_ids_max:500,photo_collections_max:64,photo_collection_name_max_len:48,photo_name_max_len:64,wallpaper_upload_max_bytes:15728640,media_import_batch_max:100,wallpaper_original_max_edge:1600,announce_title_max_len:64,announce_message_max_len:500,doorbell_test_reply_max_len:160,ble_signature_spots_max:6,ble_offset_max_db:25,ble_ref_power_min_dbm:-90,ble_ref_power_max_dbm:-30,ble_attenuation_min:1.5,ble_attenuation_max:4.5,ble_max_radius_min_m:2,ble_max_radius_max_m:50,ble_max_velocity_min_mps:.5,ble_max_velocity_max_mps:15,ble_away_timeout_min_s:30,ble_away_timeout_max_s:900,area_follow_dwell_min_s:3,area_follow_dwell_max_s:60,fusion_threshold_min_pct:20,fusion_threshold_max_pct:95,illuminance_dark_lux_min:0,illuminance_dark_lux_max:500,illuminance_bright_lux_min:1,illuminance_bright_lux_max:1e5,half_step_volume_entities_max:128,persisted_matched_ble_addresses_max:8,intercom_calls_max:4,intercom_ring_timeout_s:30,intercom_max_duration_s:300,camera_stream_subscribers_max:32,camera_stream_subscribers_per_device_max:2,photo_library_page_size_max:72},zi=[{id:"okay_nabu",name:"Okay Nabu",sensKey:"ww_sens_okay_nabu",cutoffKey:"ww_cutoff_okay_nabu",presets:{"Slightly sensitive":217,"Moderately sensitive":176,"Very sensitive":143},verifiedPresets:{"Slightly sensitive":128,"Moderately sensitive":102,"Very sensitive":77}},{id:"hey_jarvis",name:"Hey Jarvis",sensKey:"ww_sens_hey_jarvis",cutoffKey:"ww_cutoff_hey_jarvis",presets:{"Slightly sensitive":247,"Moderately sensitive":235,"Very sensitive":212},verifiedPresets:{"Slightly sensitive":128,"Moderately sensitive":102,"Very sensitive":77}},{id:"hey_mycroft",name:"Hey Mycroft",sensKey:"ww_sens_hey_mycroft",cutoffKey:"ww_cutoff_hey_mycroft",presets:{"Slightly sensitive":253,"Moderately sensitive":242,"Very sensitive":237},verifiedPresets:{"Slightly sensitive":128,"Moderately sensitive":102,"Very sensitive":77}}],Ro=["restart","find_my","activate_screensaver","deactivate_screensaver","set_profiler_on","set_profiler_off","request_telemetry","trigger_va","dismiss_ringing","cancel_timer","reset_stopwatch"],$n=["set_ble_scanner_offset","set_area_fusion","set_area_illuminance","set_area_climate","calibrate_area_illuminance","capture_ble_area_signature","clear_ble_area_signature","send_announcement","check_system_updates","clear_internal_logs","remove_device","add_latter_device","ignore_discovered_device","unignore_discovered_device","add_ble_device","create_device_group","delete_device_group","update_group_baseline","apply_batch_device_setting","test_doorbell_speaker","mint_camera_preview_url","delete_photo","create_photo_collection","rename_photo_collection","delete_photo_collection","update_photo_metadata","bulk_update_photos","browse_photo_library","browse_media_folder","import_media_photos","save_system_config","rotate_signing_key","set_security_pin"],$e=new Set($n),Hn=["esphome_entity_action","device_action","set_device_photo_pool","save_device_config","copy_pinned_from_device"],Io=new Set(Hn),he=new Set(["screensaver_brightness"]),Lt=[{token:"app:pinned",label:"Pinned",group:"Apps",dockOnly:!0},{token:"app:music",label:"Music",group:"Apps"},{token:"app:home_hub",label:"Home Hub",group:"Apps"},{token:"app:cameras",label:"Cameras",group:"Apps"},{token:"app:area",label:"Area Control",group:"Apps"},{token:"app:remote",label:"Remote",group:"Apps"},{token:"app:weather",label:"Sky & Weather",group:"Apps"},{token:"app:time",label:"Time",group:"Apps"},{token:"app:calendar",label:"Calendar",group:"Apps"},{token:"app:tools",label:"Tools",group:"Apps"},{token:"app:games",label:"Games",group:"Apps"},{token:"app:clock",label:"Clock Face",group:"Apps"},{token:"home_hub:alarm",label:"Security Alarm",group:"Home hub"},{token:"home_hub:intercom",label:"Broadcast",group:"Home hub"},{token:"home_hub:thermostat",label:"Thermostat",group:"Home hub"},{token:"home_hub:entry",label:"Entry & Garage",group:"Home hub"},{token:"home_hub:vacuum",label:"Robot Vacuum",group:"Home hub"},{token:"cameras:grid",label:"Cameras: Grid",group:"Cameras"},{token:"cameras:single",label:"Cameras: Live",group:"Cameras"},{token:"cameras:carousel",label:"Cameras: Carousel",group:"Cameras"},{token:"cameras:pinned",label:"Cameras: Pinned",group:"Cameras"},{token:"area:picker",label:"Switch Area",group:"Area control"},{token:"area:pinned",label:"Area: Pinned",group:"Area control"},{token:"area:scene",label:"Area: Scenes",group:"Area control"},{token:"area:light",label:"Area: Lights",group:"Area control"},{token:"area:cover",label:"Area: Blinds & Curtains",group:"Area control"},{token:"area:fan",label:"Area: Fans",group:"Area control"},{token:"area:switch",label:"Area: Switches",group:"Area control"},{token:"area:climate",label:"Area: Climate",group:"Area control"},{token:"area:media",label:"Area: Media",group:"Area control"},{token:"weather:current",label:"Current Weather",group:"Sky & weather"},{token:"weather:forecast",label:"5-Day Forecast",group:"Sky & weather"},{token:"weather:sun",label:"Sun Path",group:"Sky & weather"},{token:"weather:moon",label:"Moon Phase",group:"Sky & weather"},{token:"time:clock",label:"World Clocks",group:"Time"},{token:"time:timers",label:"Timers",group:"Time"},{token:"time:alarms",label:"Alarms",group:"Time"},{token:"time:stopwatch",label:"Stopwatch",group:"Time"},{token:"calendar:overview",label:"Upcoming Events",group:"Calendar"},{token:"calendar:day",label:"Day View",group:"Calendar"},{token:"calendar:week",label:"Week View",group:"Calendar"},{token:"calendar:month",label:"Month View",group:"Calendar"},{token:"music:speakers",label:"Speakers",group:"Music"},{token:"music:library",label:"Music Library",group:"Music"},{token:"music:favorites",label:"Favorites",group:"Music"},{token:"music:playlists",label:"Playlists",group:"Music"},{token:"music:queue",label:"Playback Queue",group:"Music"},{token:"music:album_tracks",label:"Album Tracks",group:"Music"},{token:"music:lyrics",label:"Music Lyrics",group:"Music"},{token:"music:info",label:"Track Info",group:"Music"},{token:"remote:devices",label:"Remote Devices",group:"Remote"},{token:"tools:stopwatch",label:"Chronograph",group:"Tools",capability:"round"},{token:"tools:level",label:"Bubble Level",group:"Tools",capability:"imu"},{token:"tools:flashlight",label:"Flashlight",group:"Tools"},{token:"tools:calculator",label:"Calculator",group:"Tools"},{token:"tools:dice",label:"Dice Roll",group:"Tools"},{token:"tools:coin_flip",label:"Coin Flip",group:"Tools"},{token:"games:marbles",label:"Marbles",group:"Games",capability:"imu"},{token:"games:archery",label:"Archery",group:"Games",capability:"imu"},{token:"games:bricks",label:"Bricks",group:"Games"},{token:"games:blocks",label:"Blocks",group:"Games",capability:"no_imu"},{token:"games:drop_four",label:"Drop Four",group:"Games",capability:"no_imu"},{token:"settings:display",label:"Display",group:"Settings"},{token:"settings:interface",label:"Interface",group:"Settings"},{token:"settings:audio",label:"Audio",group:"Settings"},{token:"settings:power",label:"Power",group:"Settings"},{token:"settings:presence",label:"Presence",group:"Settings"},{token:"settings:system",label:"System",group:"Settings"},{token:"settings:update",label:"Software Update",group:"Settings"},{token:"settings:info",label:"Device Info",group:"Settings"}],Eo=[{token:"calendar",label:"Calendar"},{token:"music_queue",label:"Music queue"},{token:"stopwatch",label:"Stopwatch"},{token:"alarms",label:"Alarms"},{token:"timers",label:"Timers"}],Oo=[{token:"pinned",label:"Pinned"},{token:"scene",label:"Scenes"},{token:"light",label:"Lights"},{token:"cover",label:"Blinds & curtains"},{token:"fan",label:"Fans"},{token:"switch",label:"Switches"},{token:"climate",label:"Climate"},{token:"media",label:"Media"}],Lo=[{token:"alarm",label:"Security alarm"},{token:"intercom",label:"Broadcast"},{token:"thermostat",label:"Thermostat"},{token:"entry",label:"Entry & garage"},{token:"vacuum",label:"Robot vacuum"}],rt=[{token:"stopwatch",label:"Chronograph",capability:"round"},{token:"level",label:"Bubble level",capability:"imu"},{token:"flashlight",label:"Flashlight"},{token:"calculator",label:"Calculator"},{token:"dice",label:"Dice roll"},{token:"coin_flip",label:"Coin flip"}],nt=[{token:"blocks",label:"Blocks",capability:"no_imu"},{token:"drop_four",label:"Drop Four",capability:"no_imu"},{token:"marbles",label:"Marbles",capability:"imu"},{token:"archery",label:"Archery",capability:"imu"},{token:"bricks",label:"Bricks"}],qn=[{token:"glass",label:"Frosted glass"},{token:"inverted",label:"Inverted badge"}],Bo=[{token:"default",label:"Default"},{token:"primary",label:"Theme"},{token:"gold",label:"Amber"},{token:"green",label:"Green"},{token:"red",label:"Red"},{token:"orange",label:"Orange"}],Fi={light:["toggle","inspect","turn_on","turn_off"],switch:["toggle","inspect","turn_on","turn_off"],input_boolean:["toggle","inspect","turn_on","turn_off"],fan:["toggle","inspect","turn_on","turn_off"],cover:["toggle","inspect","open_cover","close_cover","stop_cover"],valve:["toggle","open_valve","close_valve","stop_valve"],scene:["turn_on"],script:["turn_on","turn_off"],automation:["trigger","toggle","turn_on","turn_off"],button:["press"],input_button:["press"],lock:["lock","unlock","open"],alarm_control_panel:["disarm","arm_home","arm_away","arm_night","arm_vacation"],vacuum:["start","pause","return_to_base","stop","clean_spot","locate"],lawn_mower:["start_mowing","pause","dock"],media_player:["media_play_pause","turn_on","turn_off","media_next_track"],climate:["inspect","turn_on","turn_off"],humidifier:["toggle","turn_on","turn_off"],siren:["turn_on","turn_off"],water_heater:["turn_on","turn_off"],select:["select_next","select_previous"],input_select:["select_next","select_previous"],sensor:["none"],binary_sensor:["none"],person:["none"],weather:["none"],device_tracker:["none"],counter:["none"],number:["none"],input_number:["none"]},Gn={pocket_carry:{is_round:!0,has_imu:!0,has_battery:!0,has_ble_beacon:!0,is_roaming_device:!0,hw_jpeg:!1,grid_cols:2,grid_rows:3},handhelds:{is_round:!1,has_imu:null,has_battery:!0,has_ble_beacon:!0,is_roaming_device:!0,hw_jpeg:null,default_hw_jpeg:!0,grid_cols:2,grid_rows:3},wearables:{is_round:!1,has_imu:!0,has_battery:!0,has_ble_beacon:!0,is_roaming_device:!0,hw_jpeg:!1,grid_cols:2,grid_rows:3},wall_panels:{is_round:!1,has_imu:!1,has_battery:!1,has_ble_beacon:!0,is_roaming_device:!1,hw_jpeg:!0,grid_cols:3,grid_rows:3}},Vn=[{iana:"Etc/GMT+12",label:"UTC-12:00 \u2014 International Date Line West"},{iana:"Pacific/Pago_Pago",label:"UTC-11:00 \u2014 Samoa Standard Time (SST)"},{iana:"Pacific/Honolulu",label:"UTC-10:00 \u2014 Hawaii-Aleutian Standard Time (HST)"},{iana:"Pacific/Marquesas",label:"UTC-09:30 \u2014 Marquesas Time (MART)"},{iana:"America/Anchorage",label:"UTC-09:00 \u2014 Alaska Time (AKST/AKDT)"},{iana:"America/Los_Angeles",label:"UTC-08:00 \u2014 Pacific Time (PST/PDT)"},{iana:"Etc/GMT+8",label:"UTC-08:00 \u2014 Coordinated Universal Time-08 (No DST)"},{iana:"America/Denver",label:"UTC-07:00 \u2014 Mountain Time (MST/MDT)"},{iana:"America/Phoenix",label:"UTC-07:00 \u2014 Mountain Standard Time (MST, No DST)"},{iana:"America/Chicago",label:"UTC-06:00 \u2014 Central Time (CST/CDT)"},{iana:"America/Regina",label:"UTC-06:00 \u2014 Central Standard Time (CST, No DST)"},{iana:"America/New_York",label:"UTC-05:00 \u2014 Eastern Time (EST/EDT)"},{iana:"America/Lima",label:"UTC-05:00 \u2014 Eastern Standard Time (EST, No DST)"},{iana:"America/Halifax",label:"UTC-04:00 \u2014 Atlantic Time (AST/ADT)"},{iana:"America/Puerto_Rico",label:"UTC-04:00 \u2014 Atlantic Standard Time (AST, No DST)"},{iana:"America/St_Johns",label:"UTC-03:30 \u2014 Newfoundland Time (NST/NDT)"},{iana:"America/Sao_Paulo",label:"UTC-03:00 \u2014 South America Eastern Time (BRT/ART)"},{iana:"Etc/GMT+2",label:"UTC-02:00 \u2014 Coordinated Universal Time-02"},{iana:"Atlantic/Azores",label:"UTC-01:00 \u2014 Azores Time (AZOT/AZOST)"},{iana:"Atlantic/Cape_Verde",label:"UTC-01:00 \u2014 Cape Verde Time (CVT, No DST)"},{iana:"Atlantic/Reykjavik",label:"UTC+00:00 \u2014 Greenwich Mean Time (GMT, No DST)"},{iana:"Europe/London",label:"UTC+00:00 \u2014 Western European Time (GMT/BST)"},{iana:"Europe/Berlin",label:"UTC+01:00 \u2014 Central European Time (CET/CEST)"},{iana:"Africa/Lagos",label:"UTC+01:00 \u2014 West Africa Time (WAT, No DST)"},{iana:"Europe/Athens",label:"UTC+02:00 \u2014 Eastern European Time (EET/EEST)"},{iana:"Africa/Johannesburg",label:"UTC+02:00 \u2014 Central / South Africa Time (CAT/SAST)"},{iana:"Asia/Riyadh",label:"UTC+03:00 \u2014 Arabia / East Africa Time (AST/EAT)"},{iana:"Asia/Tehran",label:"UTC+03:30 \u2014 Iran Standard Time (IRST)"},{iana:"Asia/Dubai",label:"UTC+04:00 \u2014 Gulf Standard Time (GST)"},{iana:"Asia/Kabul",label:"UTC+04:30 \u2014 Afghanistan Time (AFT)"},{iana:"Asia/Karachi",label:"UTC+05:00 \u2014 Pakistan / West Asia Time (PKT)"},{iana:"Asia/Kolkata",label:"UTC+05:30 \u2014 India / Sri Lanka Standard Time (IST)"},{iana:"Asia/Kathmandu",label:"UTC+05:45 \u2014 Nepal Time (NPT)"},{iana:"Asia/Dhaka",label:"UTC+06:00 \u2014 Bangladesh / Central Asia Time (BST)"},{iana:"Asia/Yangon",label:"UTC+06:30 \u2014 Myanmar Time (MMT)"},{iana:"Asia/Bangkok",label:"UTC+07:00 \u2014 Indochina Time (ICT)"},{iana:"Asia/Singapore",label:"UTC+08:00 \u2014 China / Singapore / AWST (CST/SGT/AWST)"},{iana:"Australia/Eucla",label:"UTC+08:45 \u2014 Australian Central Western Time (ACWST)"},{iana:"Asia/Tokyo",label:"UTC+09:00 \u2014 Japan / Korea Standard Time (JST/KST)"},{iana:"Australia/Adelaide",label:"UTC+09:30 \u2014 Australian Central Time (ACST/ACDT)"},{iana:"Australia/Darwin",label:"UTC+09:30 \u2014 Australian Central Standard Time (ACST, No DST)"},{iana:"Australia/Sydney",label:"UTC+10:00 \u2014 Australian Eastern Time (AEST/AEDT)"},{iana:"Australia/Brisbane",label:"UTC+10:00 \u2014 Australian Eastern Standard Time (AEST, No DST)"},{iana:"Australia/Lord_Howe",label:"UTC+10:30 \u2014 Lord Howe Time (LHST/LHDT)"},{iana:"Pacific/Guadalcanal",label:"UTC+11:00 \u2014 Solomon Islands / New Caledonia Time (SBT)"},{iana:"Pacific/Auckland",label:"UTC+12:00 \u2014 New Zealand Time (NZST/NZDT)"},{iana:"Etc/GMT-12",label:"UTC+12:00 \u2014 Coordinated Universal Time+12 (No DST)"},{iana:"Pacific/Chatham",label:"UTC+12:45 \u2014 Chatham Islands Time (CHAST/CHADT)"},{iana:"Pacific/Tongatapu",label:"UTC+13:00 \u2014 Tonga / Phoenix Islands Time (TOT)"},{iana:"Pacific/Kiritimati",label:"UTC+14:00 \u2014 Line Islands Time (LINT)"}],Bt=[{key:"wake_word_mode",label:"Wake word mode",domain:"select",default:"Docked Only",section:"audio",group_tier:"behavior",options:["Docked Only","Always On","Disabled"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"tap_to_wake",label:"Tap to wake",domain:"select",default:"Docked Only",section:"power",group_tier:"behavior",options:["Single Tap","Double Tap","Docked Only","Disabled"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"pickup_to_wake",label:"Pickup to wake",domain:"select",default:"Docked Only",section:"power",group_tier:"behavior",options:["Always On","Docked Only","Disabled"],min:null,max:null,step:null,unit:"",capability:"imu"},{key:"battery_screen_timeout",label:"Battery screen timeout",domain:"select",default:"30s",section:"power",group_tier:"behavior",options:["10s","15s","30s","1 min","2 min","Never"],min:null,max:null,step:null,unit:"",capability:"battery"},{key:"docked_idle_timeout",label:"Docked idle timeout",domain:"select",default:"1 min",section:"power",group_tier:"behavior",options:["10s","15s","30s","1 min","2 min","5 min","Never"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"battery_hibernate_timeout",label:"Battery hibernate timeout",domain:"select",default:"15 min",section:"power",group_tier:"behavior",options:["5 min","10 min","15 min","30 min","Disabled"],min:null,max:null,step:null,unit:"",capability:"battery"},{key:"screensaver_mode",label:"Screensaver mode",domain:"select",default:"Docked Only",section:"display",group_tier:"behavior",options:["Docked Only","Always","Never"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"screensaver_style",label:"Screensaver style",domain:"select",default:"Clock Face",section:"display",group_tier:"display",options:["Clock Face","Photo Frame","Camera View","Aurora","Starfield","Digital Rain","Fireworks","Bioluminescent Reef","Orbital Orrery","Prism Silk","Rain on Glass"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"auto_brightness_mode",label:"Auto brightness mode",domain:"select",default:"Sun Synchronized",section:"display",group_tier:null,options:["Disabled","Sun Synchronized","Time Schedule","Ambient Light"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"manual_brightness",label:"Manual brightness",domain:"number",default:70,section:"display",group_tier:null,options:[],min:1,max:100,step:1,unit:"%",capability:"always"},{key:"day_brightness",label:"Day brightness",domain:"number",default:80,section:"display",group_tier:null,options:[],min:1,max:100,step:1,unit:"%",capability:"always"},{key:"night_brightness",label:"Night brightness",domain:"number",default:20,section:"display",group_tier:null,options:[],min:1,max:100,step:1,unit:"%",capability:"always"},{key:"day_start_hour",label:"Day start hour",domain:"number",default:7,section:"display",group_tier:null,options:[],min:0,max:23,step:1,unit:":00",capability:"always"},{key:"night_start_hour",label:"Night start hour",domain:"number",default:20,section:"display",group_tier:null,options:[],min:0,max:23,step:1,unit:":00",capability:"always"},{key:"accent_color",label:"Accent color",domain:"select",default:"Steel Blue",section:"display",group_tier:"display",options:["Steel Blue","Pink","Blue","Green","Custom"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"va_visual_profile",label:"Visual profile",domain:"select",default:"Nebula",section:"display",group_tier:"display",options:["Nebula","Solaris","Reticle","Filament","Mirage","Ridge","Bloom","Rim Aura","Jazzy"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_screen_enabled",label:"Enable Home screen",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"start_screen",label:"Start screen",domain:"select",default:"Home",section:"interface",group_tier:"interface",options:["Home","Pinned","Time App","Calendar","Clock Face","Media","Home Hub","Area Controls","Remote","Weather","Cameras","Games","Tools"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"return_to_home_timeout",label:"Return to Home timeout",domain:"select",default:"30s",section:"interface",group_tier:"interface",options:["15s","30s","1 min","2 min","5 min","10 min","Never"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"clock_face",label:"Clock face",domain:"select",default:"Minimal Digital",section:"interface",group_tier:"interface",options:["Minimal Digital","Split-Flap","Hybrid Ring","Chronograph","Poster Stack","Nixie Tube","Word Clock","Live Weather"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"time_format",label:"Time format",domain:"select",default:"12-Hour (AM/PM)",section:"interface",group_tier:"interface",options:["12-Hour (AM/PM)","24-Hour"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"weather_background",label:"Live weather background on Home",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_sun",label:"Sun",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_moon",label:"Moon",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"wake_greeting",label:"Wake greeting",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"album_art_style",label:"Album art style",domain:"select",default:"Full Screen",section:"interface",group_tier:"interface",options:["Full Screen","Letterbox","Standard","None"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"music_overlay_style",label:"Overlay style",domain:"select",default:"Art + Metadata",section:"interface",group_tier:"interface",options:["Art Only","Art + Metadata","Always Visible"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"music_auto_open",label:"Auto-open on play",domain:"select",default:"Now Playing",section:"interface",group_tier:"interface",options:["Now Playing","Lyrics","Off"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"album_sort_order",label:"Album sort order",domain:"select",default:"Alphabetical",section:"interface",group_tier:"interface",options:["Alphabetical","Newest on Top","Oldest on Top"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"artist_album_sort_order",label:"Artist album sort order",domain:"select",default:"Oldest on Top",section:"interface",group_tier:"interface",options:["Oldest on Top","Newest on Top","Alphabetical"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"podcast_sort_order",label:"Podcast sort order",domain:"select",default:"Newest on Top",section:"interface",group_tier:"interface",options:["Newest on Top","Oldest on Top"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"ww_sens_okay_nabu",label:"Okay Nabu sensitivity",domain:"select",default:"Slightly sensitive",section:"audio",group_tier:null,options:["Slightly sensitive","Moderately sensitive","Very sensitive","Custom"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"ww_sens_hey_jarvis",label:"Hey Jarvis sensitivity",domain:"select",default:"Slightly sensitive",section:"audio",group_tier:null,options:["Slightly sensitive","Moderately sensitive","Very sensitive","Custom"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"ww_sens_hey_mycroft",label:"Hey Mycroft sensitivity",domain:"select",default:"Slightly sensitive",section:"audio",group_tier:null,options:["Slightly sensitive","Moderately sensitive","Very sensitive","Custom"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"wake_screen_on_assist",label:"Wake screen on Assist",domain:"switch",default:!0,section:"audio",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"alert_volume",label:"Alert volume",domain:"number",default:80,section:"audio",group_tier:null,options:[],min:20,max:100,step:5,unit:"%",capability:"always"},{key:"volume_step_size",label:"Local volume step",domain:"number",default:5,section:"audio",group_tier:null,options:[],min:1,max:10,step:1,unit:"%",capability:"always"},{key:"game_sound_effects",label:"Game sound effects",domain:"switch",default:!0,section:"audio",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"ble_beacon_mode",label:"BLE beacon mode",domain:"select",default:"Handheld Only",section:"presence",group_tier:"behavior",options:["Handheld Only","Handheld + Screen Off","Always"],min:null,max:null,step:null,unit:"",capability:"beacon_battery"},{key:"weather_sim_condition",label:"Weather simulation",domain:"select",default:"Live (Home Assistant)",section:"developer",group_tier:null,options:["Live (Home Assistant)","Clear Night","Sunny / Clear Day","Partly Cloudy (Day)","Partly Cloudy (Night)","Cloudy / Overcast (Day)","Cloudy / Overcast (Night)","Fog / Mist (Day)","Fog / Mist (Night)","Rainy (Day)","Rainy (Night)","Pouring / Heavy Rain (Day)","Pouring / Heavy Rain (Night)","Snow (Day)","Snow (Night)","Thunderstorm (Day)","Thunderstorm (Night)","Windy (Day)","Windy (Night)"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_clock_tap_action",label:"Home time tap",domain:"select",default:"Time App",section:"interface",group_tier:"interface",options:["Time App","Clock Face","None"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_date_tap_action",label:"Home date tap",domain:"select",default:"Overview",section:"interface",group_tier:"interface",options:["Day View","Overview","None"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"local_clock_label",label:"Local clock label",domain:"text",default:"",section:"interface",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"show_utc_clock",label:"Show UTC clock",domain:"switch",default:!1,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"world_clocks",label:"World clocks",domain:"text",default:"",section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"alarms_summary",label:"Alarms",domain:"text",default:"07:00|0|1;08:30|0|2",section:"overview",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"calendar_lookahead_days",label:"Overview lookahead",domain:"number",default:30,section:"interface",group_tier:"interface",options:[],min:7,max:60,step:1,unit:"d",capability:"always"},{key:"calendar_week_start",label:"Start week on",domain:"select",default:"Sunday",section:"interface",group_tier:"interface",options:["Sunday","Monday"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"bedtime_active",label:"Bedtime mode",domain:"switch",default:!1,section:"power",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"bedtime_display",label:"Idle display in bedtime",domain:"select",default:"Ambient Clock",section:"power",group_tier:null,options:["Screen Off","Ambient Clock"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"bedtime_schedule",label:"Bedtime schedule",domain:"switch",default:!1,section:"power",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"bedtime_start_hour",label:"Bedtime starts",domain:"number",default:22,section:"power",group_tier:null,options:[],min:0,max:23,step:1,unit:":00",capability:"always"},{key:"bedtime_end_hour",label:"Bedtime ends",domain:"number",default:7,section:"power",group_tier:null,options:[],min:0,max:23,step:1,unit:":00",capability:"always"},{key:"bedtime_brightness",label:"Bedtime brightness",domain:"number",default:5,section:"power",group_tier:null,options:[],min:1,max:100,step:1,unit:"%",capability:"always"},{key:"camera_default_view",label:"Default view",domain:"select",default:"Grid",section:"interface",group_tier:"interface",options:["Grid","Single","Carousel","Pinned"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"camera_carousel_interval",label:"Carousel interval",domain:"select",default:"15s",section:"interface",group_tier:"interface",options:["10s","15s","30s","60s"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"camera_framing",label:"Video framing",domain:"select",default:"Uncropped",section:"interface",group_tier:"interface",options:["Uncropped","Fill"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"camera_stream_mode",label:"Stream mode",domain:"select",default:"Auto",section:"interface",group_tier:"interface",options:["Auto","Low Bandwidth","Snapshots"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"camera_doorbell_popup",label:"Doorbell ring popup",domain:"select",default:"Snapshot",section:"interface",group_tier:"interface",options:["Snapshot","Live Video"],min:null,max:null,step:null,unit:"",capability:"hw_jpeg"},{key:"screensaver_photo_clock",label:"Show subtle clock",domain:"switch",default:!1,section:"display",group_tier:"display",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"weather_app_background",label:"Live weather background",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"do_not_disturb",label:"Do not disturb",domain:"switch",default:!1,section:"power",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"glass_style",label:"Glass style",domain:"select",default:"Auto",section:"display",group_tier:"display",options:["Auto","Clear","Dark"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_show_date",label:"Show date",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_show_time",label:"Show time",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_show_weather",label:"Show weather",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_weather_tap_action",label:"Home weather tap",domain:"select",default:"Current Weather",section:"interface",group_tier:"interface",options:["Current Weather","5-Day Forecast","None"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"home_show_battery",label:"Show battery",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"battery"},{key:"settings_access_policy",label:"On-device settings access",domain:"select",default:"Open",section:"system",group_tier:"interface",options:["Open","Require PIN","Studio Only"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"bedtime_mute_wake_word",label:"Mute wake word in bedtime",domain:"switch",default:!1,section:"power",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"notify_wake_policy",label:"Wake screen on notifications",domain:"select",default:"Always",section:"power",group_tier:null,options:["Always","Warning & Critical","Critical Only","Never"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"dnd_allow_critical",label:"Allow critical alerts in Do not disturb",domain:"switch",default:!0,section:"power",group_tier:null,options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"screensaver_brightness",label:"Screensaver brightness",domain:"number",default:0,section:"display",group_tier:"display",options:[],min:0,max:100,step:1,unit:"%",capability:"always"},{key:"wallpaper_scrim",label:"Wallpaper dimming",domain:"select",default:"Medium",section:"display",group_tier:"display",options:["Light","Medium","Dark"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"calendar_default_tab",label:"Default calendar view",domain:"select",default:"Overview",section:"interface",group_tier:"interface",options:["Overview","Day","Week","Month"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"music_default_tab",label:"Default music view",domain:"select",default:"Now Playing",section:"interface",group_tier:"interface",options:["Now Playing","Library","Queue"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"camera_hud_timeout",label:"Overlay auto-hide",domain:"select",default:"6s",section:"interface",group_tier:"interface",options:["3s","6s","10s","Always On"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"show_clock_seconds",label:"Show seconds",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"ww_cutoff_okay_nabu",label:"Okay Nabu custom cutoff",domain:"number",default:230,section:"audio",group_tier:null,options:[],min:77,max:254,step:1,unit:"",capability:"always"},{key:"ww_cutoff_hey_jarvis",label:"Hey Jarvis custom cutoff",domain:"number",default:251,section:"audio",group_tier:null,options:[],min:77,max:254,step:1,unit:"",capability:"always"},{key:"ww_cutoff_hey_mycroft",label:"Hey Mycroft custom cutoff",domain:"number",default:254,section:"audio",group_tier:null,options:[],min:77,max:254,step:1,unit:"",capability:"always"},{key:"screensaver_clock_face",label:"Screensaver clock face",domain:"select",default:"Match Clock Face",section:"display",group_tier:"display",options:["Match Clock Face","Minimal Digital","Split-Flap","Hybrid Ring","Chronograph","Poster Stack","Nixie Tube","Word Clock","Live Weather"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"clock_show_weather",label:"Show weather on clock",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"clock_show_alarm",label:"Show next alarm on clock",domain:"switch",default:!0,section:"interface",group_tier:"interface",options:[],min:null,max:null,step:null,unit:"",capability:"always"},{key:"nav_bar_overflow",label:"Overflow menu style",domain:"select",default:"Scrollable",section:"interface",group_tier:"interface",options:["Scrollable","More Menu"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"screensaver_camera_layout",label:"Camera layout",domain:"select",default:"Grid",section:"display",group_tier:"display",options:["Grid","Single"],min:null,max:null,step:null,unit:"",capability:"always"},{key:"screensaver_camera_clock",label:"Show subtle clock",domain:"switch",default:!1,section:"display",group_tier:"display",options:[],min:null,max:null,step:null,unit:"",capability:"always"}],$=Object.fromEntries(Bt.map(t=>[t.key,t]));var No=["app:pinned","app:music","app:home_hub","app:cameras","app:area","app:remote","app:games","app:tools"],Kn="calendar,music_queue,stopwatch,alarms,timers",Uo=["calendar","music_queue","stopwatch","alarms","timers"],Wn="pinned,scene,light,cover,fan,switch,climate,media",zo=["pinned","scene","light","cover","fan","switch","climate","media"],jn="alarm,intercom,thermostat,entry,vacuum",Fo=["alarm","intercom","thermostat","entry","vacuum"],Yn="stopwatch,level,flashlight,calculator,dice,coin_flip",$o=["stopwatch","level","flashlight","calculator","dice","coin_flip"],Xn="blocks,drop_four,marbles,archery,bricks",Ho=["blocks","drop_four","marbles","archery","bricks"];var Go=globalThis,$i=t=>t,Nt=Go.trustedTypes,Hi=Nt?Nt.createPolicy("lit-html",{createHTML:t=>t}):void 0,Vo="$lit$",ie=`lit$${Math.random().toFixed(9).slice(2)}$`,Ko="?"+ie,Zn=`<${Ko}>`,Pe=document,lt=()=>Pe.createComment(""),dt=t=>t===null||typeof t!="object"&&typeof t!="function",Wo=Array.isArray,ji=t=>Wo(t)||typeof t?.[Symbol.iterator]=="function",qo=`[ 	
\f\r]`,at=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,qi=/-->/g,Gi=/>/g,Ae=RegExp(`>|${qo}(?:([^\\s"'>=/]+)(${qo}*=${qo}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),Vi=/'/g,Ki=/"/g,Yi=/^(?:script|style|textarea|title)$/i,jo=t=>(e,...o)=>({_$litType$:t,strings:e,values:o}),se=jo(1),Qn=jo(2),wl=jo(3),I=Symbol.for("lit-noChange"),M=Symbol.for("lit-nothing"),Wi=new WeakMap,Te=Pe.createTreeWalker(Pe,129);function Xi(t,e){if(!Wo(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return Hi!==void 0?Hi.createHTML(e):e}var Zi=(t,e)=>{let o=t.length-1,i=[],s,r=e===2?"<svg>":e===3?"<math>":"",n=at;for(let a=0;a<o;a++){let l=t[a],c,u,d=-1,m=0;for(;m<l.length&&(n.lastIndex=m,u=n.exec(l),u!==null);)m=n.lastIndex,n===at?u[1]==="!--"?n=qi:u[1]!==void 0?n=Gi:u[2]!==void 0?(Yi.test(u[2])&&(s=RegExp("</"+u[2],"g")),n=Ae):u[3]!==void 0&&(n=Ae):n===Ae?u[0]===">"?(n=s??at,d=-1):u[1]===void 0?d=-2:(d=n.lastIndex-u[2].length,c=u[1],n=u[3]===void 0?Ae:u[3]==='"'?Ki:Vi):n===Ki||n===Vi?n=Ae:n===qi||n===Gi?n=at:(n=Ae,s=void 0);let p=n===Ae&&t[a+1].startsWith("/>")?" ":"";r+=n===at?l+Zn:d>=0?(i.push(c),l.slice(0,d)+Vo+l.slice(d)+ie+p):l+ie+(d===-2?a:p)}return[Xi(t,r+(t[o]||"<?>")+(e===2?"</svg>":e===3?"</math>":"")),i]},ct=class t{constructor({strings:e,_$litType$:o},i){let s;this.parts=[];let r=0,n=0,a=e.length-1,l=this.parts,[c,u]=Zi(e,o);if(this.el=t.createElement(c,i),Te.currentNode=this.el.content,o===2||o===3){let d=this.el.content.firstChild;d.replaceWith(...d.childNodes)}for(;(s=Te.nextNode())!==null&&l.length<a;){if(s.nodeType===1){if(s.hasAttributes())for(let d of s.getAttributeNames())if(d.endsWith(Vo)){let m=u[n++],p=s.getAttribute(d).split(ie),h=/([.?@])?(.*)/.exec(m);l.push({type:1,index:r,name:h[2],strings:p,ctor:h[1]==="."?zt:h[1]==="?"?Ft:h[1]==="@"?$t:De}),s.removeAttribute(d)}else d.startsWith(ie)&&(l.push({type:6,index:r}),s.removeAttribute(d));if(Yi.test(s.tagName)){let d=s.textContent.split(ie),m=d.length-1;if(m>0){s.textContent=Nt?Nt.emptyScript:"";for(let p=0;p<m;p++)s.append(d[p],lt()),Te.nextNode(),l.push({type:2,index:++r});s.append(d[m],lt())}}}else if(s.nodeType===8)if(s.data===Ko)l.push({type:2,index:r});else{let d=-1;for(;(d=s.data.indexOf(ie,d+1))!==-1;)l.push({type:7,index:r}),d+=ie.length-1}r++}}static createElement(e,o){let i=Pe.createElement("template");return i.innerHTML=e,i}};function Me(t,e,o=t,i){if(e===I)return e;let s=i!==void 0?o._$Co?.[i]:o._$Cl,r=dt(e)?void 0:e._$litDirective$;return s?.constructor!==r&&(s?._$AO?.(!1),r===void 0?s=void 0:(s=new r(t),s._$AT(t,o,i)),i!==void 0?(o._$Co??=[])[i]=s:o._$Cl=s),s!==void 0&&(e=Me(t,s._$AS(t,e.values),s,i)),e}var Ut=class{constructor(e,o){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=o}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){let{el:{content:o},parts:i}=this._$AD,s=(e?.creationScope??Pe).importNode(o,!0);Te.currentNode=s;let r=Te.nextNode(),n=0,a=0,l=i[0];for(;l!==void 0;){if(n===l.index){let c;l.type===2?c=new He(r,r.nextSibling,this,e):l.type===1?c=new l.ctor(r,l.name,l.strings,this,e):l.type===6&&(c=new Ht(r,this,e)),this._$AV.push(c),l=i[++a]}n!==l?.index&&(r=Te.nextNode(),n++)}return Te.currentNode=Pe,s}p(e){let o=0;for(let i of this._$AV)i!==void 0&&(i.strings!==void 0?(i._$AI(e,i,o),o+=i.strings.length-2):i._$AI(e[o])),o++}},He=class t{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(e,o,i,s){this.type=2,this._$AH=M,this._$AN=void 0,this._$AA=e,this._$AB=o,this._$AM=i,this.options=s,this._$Cv=s?.isConnected??!0}get parentNode(){let e=this._$AA.parentNode,o=this._$AM;return o!==void 0&&e?.nodeType===11&&(e=o.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,o=this){e=Me(this,e,o),dt(e)?e===M||e==null||e===""?(this._$AH!==M&&this._$AR(),this._$AH=M):e!==this._$AH&&e!==I&&this._(e):e._$litType$!==void 0?this.$(e):e.nodeType!==void 0?this.T(e):ji(e)?this.k(e):this._(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==M&&dt(this._$AH)?this._$AA.nextSibling.data=e:this.T(Pe.createTextNode(e)),this._$AH=e}$(e){let{values:o,_$litType$:i}=e,s=typeof i=="number"?this._$AC(e):(i.el===void 0&&(i.el=ct.createElement(Xi(i.h,i.h[0]),this.options)),i);if(this._$AH?._$AD===s)this._$AH.p(o);else{let r=new Ut(s,this),n=r.u(this.options);r.p(o),this.T(n),this._$AH=r}}_$AC(e){let o=Wi.get(e.strings);return o===void 0&&Wi.set(e.strings,o=new ct(e)),o}k(e){Wo(this._$AH)||(this._$AH=[],this._$AR());let o=this._$AH,i,s=0;for(let r of e)s===o.length?o.push(i=new t(this.O(lt()),this.O(lt()),this,this.options)):i=o[s],i._$AI(r),s++;s<o.length&&(this._$AR(i&&i._$AB.nextSibling,s),o.length=s)}_$AR(e=this._$AA.nextSibling,o){for(this._$AP?.(!1,!0,o);e!==this._$AB;){let i=$i(e).nextSibling;$i(e).remove(),e=i}}setConnected(e){this._$AM===void 0&&(this._$Cv=e,this._$AP?.(e))}},De=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,o,i,s,r){this.type=1,this._$AH=M,this._$AN=void 0,this.element=e,this.name=o,this._$AM=s,this.options=r,i.length>2||i[0]!==""||i[1]!==""?(this._$AH=Array(i.length-1).fill(new String),this.strings=i):this._$AH=M}_$AI(e,o=this,i,s){let r=this.strings,n=!1;if(r===void 0)e=Me(this,e,o,0),n=!dt(e)||e!==this._$AH&&e!==I,n&&(this._$AH=e);else{let a=e,l,c;for(e=r[0],l=0;l<r.length-1;l++)c=Me(this,a[i+l],o,l),c===I&&(c=this._$AH[l]),n||=!dt(c)||c!==this._$AH[l],c===M?e=M:e!==M&&(e+=(c??"")+r[l+1]),this._$AH[l]=c}n&&!s&&this.j(e)}j(e){e===M?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,e??"")}},zt=class extends De{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===M?void 0:e}},Ft=class extends De{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==M)}},$t=class extends De{constructor(e,o,i,s,r){super(e,o,i,s,r),this.type=5}_$AI(e,o=this){if((e=Me(this,e,o,0)??M)===I)return;let i=this._$AH,s=e===M&&i!==M||e.capture!==i.capture||e.once!==i.once||e.passive!==i.passive,r=e!==M&&(i===M||s);s&&this.element.removeEventListener(this.name,this,i),r&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,e):this._$AH.handleEvent(e)}},Ht=class{constructor(e,o,i){this.element=e,this.type=6,this._$AN=void 0,this._$AM=o,this.options=i}get _$AU(){return this._$AM._$AU}_$AI(e){Me(this,e)}},Qi={M:Vo,P:ie,A:Ko,C:1,L:Zi,R:Ut,D:ji,V:Me,I:He,H:De,N:Ft,U:$t,B:zt,F:Ht},Jn=Go.litHtmlPolyfillSupport;Jn?.(ct,He),(Go.litHtmlVersions??=[]).push("3.3.3");var Yo=(t,e,o)=>{let i=o?.renderBefore??e,s=i._$litPart$;if(s===void 0){let r=o?.renderBefore??null;i._$litPart$=s=new He(e.insertBefore(lt(),r),r,void 0,o??{})}return s._$AI(t),s};var qt=globalThis,Gt=qt.ShadowRoot&&(qt.ShadyCSS===void 0||qt.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,Xo=Symbol(),Ji=new WeakMap,ut=class{constructor(e,o,i){if(this._$cssResult$=!0,i!==Xo)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=o}get styleSheet(){let e=this.o,o=this.t;if(Gt&&e===void 0){let i=o!==void 0&&o.length===1;i&&(e=Ji.get(o)),e===void 0&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),i&&Ji.set(o,e))}return e}toString(){return this.cssText}},es=t=>new ut(typeof t=="string"?t:t+"",void 0,Xo),B=(t,...e)=>{let o=t.length===1?t[0]:e.reduce((i,s,r)=>i+(n=>{if(n._$cssResult$===!0)return n.cssText;if(typeof n=="number")return n;throw Error("Value passed to 'css' function must be a 'css' function result: "+n+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+t[r+1],t[0]);return new ut(o,t,Xo)},ts=(t,e)=>{if(Gt)t.adoptedStyleSheets=e.map(o=>o instanceof CSSStyleSheet?o:o.styleSheet);else for(let o of e){let i=document.createElement("style"),s=qt.litNonce;s!==void 0&&i.setAttribute("nonce",s),i.textContent=o.cssText,t.appendChild(i)}},Zo=Gt?t=>t:t=>t instanceof CSSStyleSheet?(e=>{let o="";for(let i of e.cssRules)o+=i.cssText;return es(o)})(t):t;var{is:ea,defineProperty:ta,getOwnPropertyDescriptor:oa,getOwnPropertyNames:ia,getOwnPropertySymbols:sa,getPrototypeOf:ra}=Object,Vt=globalThis,os=Vt.trustedTypes,na=os?os.emptyScript:"",aa=Vt.reactiveElementPolyfillSupport,pt=(t,e)=>t,Qo={toAttribute(t,e){switch(e){case Boolean:t=t?na:null;break;case Object:case Array:t=t==null?t:JSON.stringify(t)}return t},fromAttribute(t,e){let o=t;switch(e){case Boolean:o=t!==null;break;case Number:o=t===null?null:Number(t);break;case Object:case Array:try{o=JSON.parse(t)}catch{o=null}}return o}},ss=(t,e)=>!ea(t,e),is={attribute:!0,type:String,converter:Qo,reflect:!1,useDefault:!1,hasChanged:ss};Symbol.metadata??=Symbol("metadata"),Vt.litPropertyMetadata??=new WeakMap;var re=class extends HTMLElement{static addInitializer(e){this._$Ei(),(this.l??=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,o=is){if(o.state&&(o.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((o=Object.create(o)).wrapped=!0),this.elementProperties.set(e,o),!o.noAccessor){let i=Symbol(),s=this.getPropertyDescriptor(e,i,o);s!==void 0&&ta(this.prototype,e,s)}}static getPropertyDescriptor(e,o,i){let{get:s,set:r}=oa(this.prototype,e)??{get(){return this[o]},set(n){this[o]=n}};return{get:s,set(n){let a=s?.call(this);r?.call(this,n),this.requestUpdate(e,a,i)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){return this.elementProperties.get(e)??is}static _$Ei(){if(this.hasOwnProperty(pt("elementProperties")))return;let e=ra(this);e.finalize(),e.l!==void 0&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(pt("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(pt("properties"))){let o=this.properties,i=[...ia(o),...sa(o)];for(let s of i)this.createProperty(s,o[s])}let e=this[Symbol.metadata];if(e!==null){let o=litPropertyMetadata.get(e);if(o!==void 0)for(let[i,s]of o)this.elementProperties.set(i,s)}this._$Eh=new Map;for(let[o,i]of this.elementProperties){let s=this._$Eu(o,i);s!==void 0&&this._$Eh.set(s,o)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){let o=[];if(Array.isArray(e)){let i=new Set(e.flat(1/0).reverse());for(let s of i)o.unshift(Zo(s))}else e!==void 0&&o.push(Zo(e));return o}static _$Eu(e,o){let i=o.attribute;return i===!1?void 0:typeof i=="string"?i:typeof e=="string"?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(e=>e(this))}addController(e){(this._$EO??=new Set).add(e),this.renderRoot!==void 0&&this.isConnected&&e.hostConnected?.()}removeController(e){this._$EO?.delete(e)}_$E_(){let e=new Map,o=this.constructor.elementProperties;for(let i of o.keys())this.hasOwnProperty(i)&&(e.set(i,this[i]),delete this[i]);e.size>0&&(this._$Ep=e)}createRenderRoot(){let e=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return ts(e,this.constructor.elementStyles),e}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(e=>e.hostConnected?.())}enableUpdating(e){}disconnectedCallback(){this._$EO?.forEach(e=>e.hostDisconnected?.())}attributeChangedCallback(e,o,i){this._$AK(e,i)}_$ET(e,o){let i=this.constructor.elementProperties.get(e),s=this.constructor._$Eu(e,i);if(s!==void 0&&i.reflect===!0){let r=(i.converter?.toAttribute!==void 0?i.converter:Qo).toAttribute(o,i.type);this._$Em=e,r==null?this.removeAttribute(s):this.setAttribute(s,r),this._$Em=null}}_$AK(e,o){let i=this.constructor,s=i._$Eh.get(e);if(s!==void 0&&this._$Em!==s){let r=i.getPropertyOptions(s),n=typeof r.converter=="function"?{fromAttribute:r.converter}:r.converter?.fromAttribute!==void 0?r.converter:Qo;this._$Em=s;let a=n.fromAttribute(o,r.type);this[s]=a??this._$Ej?.get(s)??a,this._$Em=null}}requestUpdate(e,o,i,s=!1,r){if(e!==void 0){let n=this.constructor;if(s===!1&&(r=this[e]),i??=n.getPropertyOptions(e),!((i.hasChanged??ss)(r,o)||i.useDefault&&i.reflect&&r===this._$Ej?.get(e)&&!this.hasAttribute(n._$Eu(e,i))))return;this.C(e,o,i)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(e,o,{useDefault:i,reflect:s,wrapped:r},n){i&&!(this._$Ej??=new Map).has(e)&&(this._$Ej.set(e,n??o??this[e]),r!==!0||n!==void 0)||(this._$AL.has(e)||(this.hasUpdated||i||(o=void 0),this._$AL.set(e,o)),s===!0&&this._$Em!==e&&(this._$Eq??=new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(o){Promise.reject(o)}let e=this.scheduleUpdate();return e!=null&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[s,r]of this._$Ep)this[s]=r;this._$Ep=void 0}let i=this.constructor.elementProperties;if(i.size>0)for(let[s,r]of i){let{wrapped:n}=r,a=this[s];n!==!0||this._$AL.has(s)||a===void 0||this.C(s,void 0,r,a)}}let e=!1,o=this._$AL;try{e=this.shouldUpdate(o),e?(this.willUpdate(o),this._$EO?.forEach(i=>i.hostUpdate?.()),this.update(o)):this._$EM()}catch(i){throw e=!1,this._$EM(),i}e&&this._$AE(o)}willUpdate(e){}_$AE(e){this._$EO?.forEach(o=>o.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&=this._$Eq.forEach(o=>this._$ET(o,this[o])),this._$EM()}updated(e){}firstUpdated(e){}};re.elementStyles=[],re.shadowRootOptions={mode:"open"},re[pt("elementProperties")]=new Map,re[pt("finalized")]=new Map,aa?.({ReactiveElement:re}),(Vt.reactiveElementVersions??=[]).push("2.1.2");var Jo=globalThis,Re=class extends re{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let e=super.createRenderRoot();return this.renderOptions.renderBefore??=e.firstChild,e}update(e){let o=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=Yo(o,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return I}};Re._$litElement$=!0,Re.finalized=!0,Jo.litElementHydrateSupport?.({LitElement:Re});var la=Jo.litElementPolyfillSupport;la?.({LitElement:Re});(Jo.litElementVersions??=[]).push("4.2.2");var N={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},ne=t=>(...e)=>({_$litDirective$:t,values:e}),Z=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,o,i){this._$Ct=e,this._$AM=o,this._$Ci=i}_$AS(e,o){return this.update(e,o)}update(e,o){return this.render(...o)}};var{I:da}=Qi,rs=t=>t;var ei=t=>t.strings===void 0,ns=()=>document.createComment(""),qe=(t,e,o)=>{let i=t._$AA.parentNode,s=e===void 0?t._$AB:e._$AA;if(o===void 0){let r=i.insertBefore(ns(),s),n=i.insertBefore(ns(),s);o=new da(r,n,t,t.options)}else{let r=o._$AB.nextSibling,n=o._$AM,a=n!==t;if(a){let l;o._$AQ?.(t),o._$AM=t,o._$AP!==void 0&&(l=t._$AU)!==n._$AU&&o._$AP(l)}if(r!==s||a){let l=o._$AA;for(;l!==r;){let c=rs(l).nextSibling;rs(i).insertBefore(l,s),l=c}}}return o},ge=(t,e,o=t)=>(t._$AI(e,o),t),ca={},Kt=(t,e=ca)=>t._$AH=e,as=t=>t._$AH,Wt=t=>{t._$AR(),t._$AA.remove()};var mt=ne(class extends Z{constructor(t){if(super(t),t.type!==N.PROPERTY&&t.type!==N.ATTRIBUTE&&t.type!==N.BOOLEAN_ATTRIBUTE)throw Error("The `live` directive is not allowed on child or event bindings");if(!ei(t))throw Error("`live` bindings can only contain a single expression")}render(t){return t}update(t,[e]){if(e===I||e===M)return e;let o=t.element,i=t.name;if(t.type===N.PROPERTY){if(e===o[i])return I}else if(t.type===N.BOOLEAN_ATTRIBUTE){if(!!e===o.hasAttribute(i))return I}else if(t.type===N.ATTRIBUTE&&o.getAttribute(i)===e+"")return I;return Kt(t),e}});var ls=(t,e,o)=>{let i=new Map;for(let s=e;s<=o;s++)i.set(t[s],s);return i},ti=ne(class extends Z{constructor(t){if(super(t),t.type!==N.CHILD)throw Error("repeat() can only be used in text expressions")}dt(t,e,o){let i;o===void 0?o=e:e!==void 0&&(i=e);let s=[],r=[],n=0;for(let a of t)s[n]=i?i(a,n):n,r[n]=o(a,n),n++;return{values:r,keys:s}}render(t,e,o){return this.dt(t,e,o).values}update(t,[e,o,i]){let s=as(t),{values:r,keys:n}=this.dt(e,o,i);if(!Array.isArray(s))return this.ut=n,r;let a=this.ut??=[],l=[],c,u,d=0,m=s.length-1,p=0,h=r.length-1;for(;d<=m&&p<=h;)if(s[d]===null)d++;else if(s[m]===null)m--;else if(a[d]===n[p])l[p]=ge(s[d],r[p]),d++,p++;else if(a[m]===n[h])l[h]=ge(s[m],r[h]),m--,h--;else if(a[d]===n[h])l[h]=ge(s[d],r[h]),qe(t,l[h+1],s[d]),d++,h--;else if(a[m]===n[p])l[p]=ge(s[m],r[p]),qe(t,s[d],s[m]),m--,p++;else if(c===void 0&&(c=ls(n,p,h),u=ls(a,d,m)),c.has(a[d]))if(c.has(a[m])){let g=u.get(n[p]),_=g!==void 0?s[g]:null;if(_===null){let f=qe(t,s[d]);ge(f,r[p]),l[p]=f}else l[p]=ge(_,r[p]),qe(t,s[d],_),s[g]=null;p++}else Wt(s[m]),m--;else Wt(s[d]),d++;for(;p<=h;){let g=qe(t,l[h+1]);ge(g,r[p]),l[p++]=g}for(;d<=m;){let g=s[d++];g!==null&&Wt(g)}return this.ut=n,Kt(t,l),I}});var ua=new Set(["button","checkbox","color","file","hidden","image","radio","range","reset","submit"]);function pa(t){if(!t)return!1;let e=t.tagName;if(e!=="INPUT"&&e!=="TEXTAREA")return!1;if(e==="INPUT"){let i=(t.type||"text").toLowerCase();if(ua.has(i))return!1}let o=typeof t.getRootNode=="function"?t.getRootNode():null;return o&&typeof o=="object"&&"activeElement"in o?o.activeElement===t:typeof document<"u"&&document.activeElement===t}var oi=class extends Z{_initialized=!1;_blurPending=!1;constructor(e){if(super(e),e.type!==N.PROPERTY&&e.type!==N.ATTRIBUTE)throw new Error("focusSafe() can only be used in property or attribute bindings")}render(e){return e===M||e===null||e===void 0?"":e}update(e,[o]){let i=o===M||o===null||o===void 0?"":o;if(this._initialized&&"element"in e&&pa(e.element)){if(!this._blurPending&&typeof e.element.addEventListener=="function"){this._blurPending=!0;let s=e.element;s.addEventListener("blur",()=>{if(this._blurPending=!1,!s.isConnected)return;let r=typeof s.getRootNode=="function"?s.getRootNode():null,n=r&&typeof r=="object"&&"host"in r?r.host:null;n&&typeof n=="object"&&"requestUpdate"in n&&typeof n.requestUpdate=="function"&&n.requestUpdate()},{once:!0})}return I}if(this._initialized=!0,this._blurPending=!1,"element"in e&&e.type===N.PROPERTY){let s=e.element;return s[e.name]!==i&&(s[e.name]=i),I}return i}},gd=ne(oi);function _d(t,e,o){if(o===void 0)return ti(t,e);let i=e,s=new Set,r=new Map;return ti(t,(a,l)=>{l===0&&(s.clear(),r.clear());let c=i(a,l);if(!s.has(c))return s.add(c),c;let u=(r.get(c)??0)+1,d=`${String(c)}__dup_${u}`;for(;s.has(d);)u+=1,d=`${String(c)}__dup_${u}`;return r.set(c,u),s.add(d),d},o)}var Ge=C.dock_items_max,ht=C.pinned_items_max,ds=C.shortcut_label_max_chars,cs=C.pinned_page_title_max_chars,D=C.pinned_grid_max_pages,W=C.pinned_grid_max_cols,j=C.pinned_grid_max_rows,jt=[{id:"pinned",dockToken:"app:pinned",startScreenLabel:"Pinned",modalTitleKey:"dialogs.app_pinned"},{id:"music",dockToken:"app:music",startScreenLabel:"Media",modalTitleKey:"dialogs.app_music"},{id:"home_hub",dockToken:"app:home_hub",startScreenLabel:"Home Hub",modalTitleKey:"dialogs.app_home_hub"},{id:"cameras",dockToken:"app:cameras",startScreenLabel:"Cameras",modalTitleKey:"dialogs.app_cameras"},{id:"area",dockToken:"app:area",startScreenLabel:"Area Controls",modalTitleKey:"dialogs.app_area"},{id:"remote",dockToken:"app:remote",startScreenLabel:"Remote",modalTitleKey:"dialogs.app_remote"},{id:"weather",dockToken:"app:weather",startScreenLabel:"Weather",modalTitleKey:"dialogs.app_weather"},{id:"time",dockToken:"app:time",startScreenLabel:"Time App",modalTitleKey:"dialogs.app_time"},{id:"calendar",dockToken:"app:calendar",startScreenLabel:"Calendar",modalTitleKey:"dialogs.app_calendar"},{id:"clock",dockToken:"app:clock",startScreenLabel:"Clock Face",modalTitleKey:"dialogs.app_clock"},{id:"tools",dockToken:"app:tools",startScreenLabel:"Tools",modalTitleKey:"dialogs.app_tools"},{id:"games",dockToken:"app:games",startScreenLabel:"Games",modalTitleKey:"dialogs.app_games"}],Ie=jt.map(t=>t.dockToken),Sd=Object.fromEntries(jt.map(t=>[t.dockToken,t.id])),kd=Object.fromEntries(jt.map(t=>[t.startScreenLabel,t.id])),xd=Object.fromEntries(jt.map(t=>[t.id,t.modalTitleKey])),Yt=T.wallpaper_upload_max_bytes,gt=36,O="__all__",us="__defaults__",ps="__uploads__",ms="__uncategorized__",Xt={dashboard:"overview",display:"display",interface:"interface",audio_voice:"audio",power:"power",presence:"presence",system:"system"},Zt={system_overview:"overview",shared_entities:"shared",photos:"photos",remotes:"remotes",system_sync:"groups",area_tracking:"presence",system_tools:"tools"},Cd=$.start_screen?.options??[],Ad=$.home_clock_tap_action?.options??[],Td=$.home_date_tap_action?.options??[],Pd=$.home_weather_tap_action?.options??[],Md=$.calendar_week_start?.options??[],Dd=C.world_clocks_max,Rd="07:00|0|1;08:30|0|2",Id=C.alarms_max,ii=$.ww_cutoff_okay_nabu?.min??77,hs=$.ww_cutoff_okay_nabu?.max??254,gs=zi.map(t=>({sensKey:t.sensKey,cutoffKey:t.cutoffKey,wakeWordName:t.name,presets:t.presets})),Qt=Object.fromEntries(gs.map(t=>[t.sensKey,t])),Ed=Object.fromEntries(gs.map(t=>[t.cutoffKey,t])),Od=$.return_to_home_timeout?.options??[],Ld=new Set(["pocket_carry","handhelds","wearables","wall_panels"]),Ve=["wallpaper_mode","wallpaper_source","wallpaper_collection","wallpaper_cycle_minutes","screensaver_photo_mode","screensaver_photo_source","screensaver_photo_collection","screensaver_cycle_minutes","screensaver_shuffle","screensaver_camera_entity","screensaver_camera_grid_entities","device_custom_color"],Ke=["dock_items","pinned_items","pinned_page_titles","area_categories","home_categories","broadcast_speaker_entities","camera_visible_entities","camera_carousel_entities","camera_pinned_entity","tools_items","games_items","activity_card","activity_sources","device_remote_group","security_pin_policy"],si={ble:"BLE",cpu:"CPU",db:"dB",dbm:"dBm",dns:"DNS",esp:"ESP",esphome:"ESPHome",ha:"HA",http:"HTTP",id:"ID",imu:"IMU",ip:"IP",ips:"IPS",led:"LED",ma:"MA",mac:"MAC",mic:"Mic",mjpeg:"MJPEG",ota:"OTA",pin:"PIN",pmu:"PMU",psram:"PSRAM",ram:"RAM",rgb:"RGB",rssi:"RSSI",rtsp:"RTSP",sram:"SRAM",ssid:"SSID",tts:"TTS",ui:"UI",url:"URL",usb:"USB",uuid:"UUID",va:"VA",wifi:"Wi-Fi","wi-fi":"Wi-Fi"};var Jt=Math.round(T.wallpaper_upload_max_bytes/(1024*1024)),ma=$.ww_cutoff_okay_nabu?.min??77,ha=$.ww_cutoff_okay_nabu?.max??254,Ee={"shell.title":"Latter","shell.toggle_ha_sidebar":"Toggle the Home Assistant sidebar","shell.install_update":"Install update","shell.rev_updated_banner":"Latter Studio was updated \u2014 reload page","shell.reload_page":"Reload page","shell.loading":"Loading Latter\u2026","shell.loading_device":"Loading Device\u2026","shell.retry":"Retry","shell.saved_status":"Saved","shell.dismiss_toast":"Dismiss notification","shell.skip_to_main":"Skip to main content","shell.opens_new_tab":"opens in new tab","nav.scope_label":"Scope","nav.devices":"Devices","nav.system":"System","nav.managed":"Managed","nav.discovered":"Discovered","nav.back_managed":"Back to Managed Devices","nav.switch_device_aria":"Switch Device","nav.device_pages_label":"Device pages","nav.system_pages_label":"System pages","nav.devices_list_label":"Devices","view.system_overview":"Overview","view.shared_entities":"Shared entities","view.photos":"Photos","view.remotes":"Media & remotes","view.system_sync":"Device groups","view.area_tracking":"Areas & presence","view.system_tools":"Tools","view.select_device_prompt":"Managed Devices","view.discovered_devices":"Discovered Devices","view.dashboard":"Overview","view.display":"Display","view.interface":"Interface","view.audio_voice":"Audio","view.power":"Power","view.presence":"Presence","view.device_system":"System","action.cancel":"Cancel","action.confirm":"Confirm","action.done":"Done","action.close":"Close","action.save":"Save","action.reset":"Reset","action.edit":"Edit","action.duplicate":"Duplicate","action.delete":"Delete","action.add":"Add","action.adopt":"Adopt","action.ignore":"Ignore","action.unignore":"Restore","action.configure":"Configure","action.run":"Run","action.install":"Install","action.refresh":"Refresh","action.dismiss":"Dismiss","action.open_esphome_device":"ESPHome device","action.open_device_page":"Device page","action.open_integration":"Open integration","action.open_repairs":"Open Repairs","action.open_ha_logs":"Open Home Assistant logs","action.open_shared_entities":"Open shared entities","action.download_backup":"Download backup","action.download_backup_first":"Download backup first","action.restore_backup":"Restore backup","action.download_diagnostics":"Download diagnostics","action.add_custom_shortcut":"Add custom shortcut","action.reset_default_dock":"Reset default dock","action.save_custom_group":"Save custom group","action.save_group":"Save group","action.save_shortcut":"Save shortcut","action.save_color":"Save color","action.add_ble_tag":"Add BLE tag","action.manage_groups":"Manage groups","action.default_icon":"Default icon","action.move_up":"Move {item} up","action.move_down":"Move {item} down","action.move_earlier":"Move {item} earlier","action.move_later":"Move {item} later","action.remove_item":"Remove {item}","action.edit_item":"Edit {item}","action.duplicate_item":"Duplicate {item}","action.configure_item":"Configure {item}","action.show_pin":"Show PIN","action.hide_pin":"Hide PIN","common.none_option":"\u2014 None \u2014","common.none_configured":"None configured","common.unassigned":"Unassigned","common.no_person":"No person","common.custom":"Custom","common.auto":"Auto","common.active":"Active","common.enabled":"Enabled","common.disabled":"Disabled","common.all_off":"All off","common.loading":"Loading\u2026","common.unknown":"\u2014","common.missing_suffix":"{id} (missing)","common.reordered_status":"Moved {item} to position {position} of {total}","common.keep_one_enabled":"Keep at least one {noun} enabled","common.pagination_nav_aria":"Pages","status.online":"Online","status.offline":"Offline","status.update":"Update available","status.firmware_update_required":"Firmware update required","status.up_to_date":"Up to date","status.away":"Away","status.scanning":"Scanning","status.sleeping":"Sleeping","status.charging":"Charging","status.plugged_in":"Plugged in","status.on_battery":"On battery","status.sleep_wake_active":"Sleep & wake active","status.stationary":"Stationary","status.roaming":"Roaming","status.phone":"Phone","status.ble_tag":"BLE tag","status.needs_attention":"Needs attention","status.pin_configured":"PIN configured","status.device_pin_configured":"Device PIN override","status.using_system_pin":"Using System PIN","status.pin_not_set":"Not set","signal.no_reading":"No reading","signal.excellent":"Excellent","signal.good":"Good","signal.fair":"Fair","signal.weak":"Weak","combobox.placeholder":"Search name, Area, or entity ID\u2026","combobox.no_matches":"No matching entities","combobox.clear":"Clear selection","combobox.showing_top":"Showing top {shown} of {total} matches","sync.conflict_reloaded":"Settings changed in another session; refreshed latest state.","sync.restarting_device":"Restarting Device\u2026","sync.hibernating_device":"Hibernating Device\u2026","sync.triggered_action":'Triggered "{label}"',"sync.device_not_found":"Requested Device was not found; showing Managed Devices.","sync.save_device_failed":"Could not save Device settings","sync.save_device_named_failed":'Could not save settings for "{title}": {error}',"sync.save_system_failed":"Could not save System settings","issue.link_ma_player":"Not linked to its Music Assistant player.","issue.missing_mapped_entity":"A chosen entity no longer exists.","issue.missing_mapped_entity_detail":"A chosen entity no longer exists: {detail}.","issue.ble_no_proxies":"BLE Area tracking is on, but no Bluetooth proxy is assigned to an Area.","issue.slot_push_failing":"Latter cannot send Area and browse pages to this Device.","issue.device_crashed":"Restarted after a crash.","issue.device_crashed_detail":"Restarted after a crash ({detail}).","issue.device_crashed_stall":"Restarted itself after its main loop stalled for 30 seconds.","issue.device_brownout":"Restarted after a power dip (brownout).","issue.firmware_rolled_back":"A firmware update failed to start; the previous firmware is running.","issue.outdated_firmware":"Firmware Protocol v1 revision is below the minimum required by this Latter release. Update the Device firmware in ESPHome.","issue.outdated_firmware_detail":"Firmware update required ({detail}). Update the Device firmware in ESPHome.","issue.integration_update_recommended":"Firmware Protocol v1 revision is newer than supported by this Latter release. Update the Latter integration in HACS.","issue.integration_update_recommended_detail":"Integration update recommended ({detail}). Update the Latter integration in HACS.","issue.generic":"Repair: {label}.","card.perimeter_security":"Security","card.perimeter_security_signing":"Security & signing","card.notifications_announcements":"Notifications & announcements","card.doorbell_intercom_audio":"Doorbell & intercom audio","card.backup_restore":"Backup & restore","card.system_device_logs":"System & Device logs","card.support_diagnostics":"Support & diagnostics","card.support_subtitle":"Version details, redacted System diagnostics, and issue reporting.","card.occupied_areas":"Occupied Areas","card.roaming_devices":"Roaming Devices","card.home_hub_weather":"Home hub & weather","card.voice_broadcasts":"Voice broadcasts","card.calendars":"Calendars","card.cameras_doorbell":"Cameras & doorbell audio","card.area_pinned":"Area pinned controls","card.custom_colors":"Custom colors","card.photo_library":"Photo library","card.remote_controls":"Remote controls","card.volume_overrides":"Speaker volume overrides","card.remote_groups":"Remote control groups","card.area_presence_sensors":"Area presence & sensors","card.ble_calibration":"Walk-around BLE calibration","card.advanced_ble":"Advanced BLE settings","support.ha_version":"Home Assistant","support.integration_version":"Latter integration","support.protocol_rev":"Protocol v1 revision","support.studio_rev":"Studio revision","support.managed_devices":"Managed Devices","support.managed_devices_value":"{total} ({displays} displays, {trackers} BLE trackers)","support.copy_summary":"Copy version summary","support.copied_summary":"Copied version summary to clipboard","support.download_system_diagnostics":"Download System diagnostics","support.documentation":"Documentation","support.report_issue":"Report an issue","sys_overview.no_devices":"No Devices","sys_overview.issues_one":"1 issue","sys_overview.issues_many":"{count} issues","sys_overview.updates_one":"1 update","sys_overview.updates_many":"{count} updates","sys_overview.all_online":"All online","sys_overview.healthy":"Healthy","sys_overview.sleeping_count":"{count} sleeping","sys_overview.away_count":"{count} away","sys_overview.scanning_count":"{count} scanning","sys_overview.offline_count":"{count} offline","sys_overview.low_battery_count":"{count} low battery","sys_overview.online_ratio":"{online} / {total} online","sys_overview.zero_devices":"0 Devices","sys_overview.ready_to_onboard":"Ready to add","sys_overview.displays_one":"1 display","sys_overview.displays_many":"{count} displays","sys_overview.phones_one":"1 phone","sys_overview.phones_many":"{count} phones","sys_overview.ble_tags_one":"1 BLE tag","sys_overview.ble_tags_many":"{count} BLE tags","sys_overview.open_device":"Open Device","sys_overview.discovered_banner_title":"Hardware ready to adopt","sys_overview.discovered_banner_one":"1 unbound Latter Device detected on your network ({names}).","sys_overview.discovered_banner_many":"{count} unbound Latter Devices detected on your network ({names}).","sys_overview.open_discovered":"View discovered Devices","sys_overview.tile_devices":"Managed Devices","sys_overview.tile_areas":"Area presence","sys_overview.occupied_count":"{count} occupied","sys_overview.areas_proxies_meta":"{areas} \u2022 {proxies}","sys_overview.areas_one":"1 Area","sys_overview.areas_many":"{count} Areas","sys_overview.proxies_one":"1 BLE proxy","sys_overview.proxies_many":"{count} BLE proxies","sys_overview.no_areas":"No Areas configured","sys_overview.tile_people_roaming":"People & roaming","sys_overview.people_assigned_one":"1 person assigned","sys_overview.people_assigned_many":"{count} people assigned","sys_overview.ble_tracked_meta":"{count} BLE-tracked","sys_overview.tile_release":"System release","sys_overview.release_not_checked":"Not checked yet","sys_overview.fw_updates_one":"1 firmware update available","sys_overview.fw_updates_many":"{count} firmware updates available","sys_overview.check_fw_updates":"Check firmware updates","sys_overview.roaming_home_ratio":"{home} / {total} home","sys_overview.no_roaming_devices":"No roaming Devices configured yet.","sys_overview.all_areas_clear":"All Areas are clear.","sys_overview.clear_areas_drawer":"Clear Areas ({count})","sys_overview.area_clear":"Clear","sys_overview.people_label":"People","sys_overview.person_label":"Person","sys_overview.devices_here_label":"Devices","sys_overview.sensors_label":"Active sensors","sys_overview.battery_label":"Battery","sys_overview.low_battery_tag":"Low battery","sys_overview.open_in_areas":"Open in Areas & presence","sys_overview.roaming_away_drawer":"Away & offline ({count})","sys_overview.active_sensors_one":"1 active sensor","sys_overview.active_sensors_many":"{count} active sensors","sys_overview.occupied":"Occupied","sys_overview.ble_proxy":"BLE proxy","sys_overview.no_ble_proxy":"No BLE proxy","sys_overview.empty_deployment":"No Home Assistant Areas or managed Devices configured yet.","sys_overview.photos_count_one":"1 photo","sys_overview.photos_count_many":"{count} photos","shared.home_hub_subtitle":"Shared weather, security, climate zones, locks, garages, and vacuums across every Device.","shared.voice_broadcasts_subtitle":"Choose speakers and quick phrases for spoken intercom broadcasts across your System.","shared.weather_label":"Weather","shared.security_alarms":"Security alarms","shared.add_alarm":"Add alarm","shared.choose_alarm":"\u2014 Choose a security alarm \u2014","shared.alarm_aria":"Security alarm","shared.remove_alarm":"Remove security alarm","shared.thermostat_zones":"Thermostat zones","shared.add_zone":"Add zone","shared.choose_thermostat":"\u2014 Choose a thermostat \u2014","shared.thermostat_aria":"Thermostat zone","shared.remove_thermostat":"Remove thermostat zone","shared.door_locks":"Door locks","shared.add_lock":"Add lock","shared.choose_lock":"\u2014 Choose a door lock \u2014","shared.lock_aria":"Door lock","shared.remove_lock":"Remove door lock","shared.garage_doors":"Garage doors","shared.add_garage":"Add garage door","shared.choose_garage":"\u2014 Choose a garage door \u2014","shared.garage_aria":"Garage door","shared.remove_garage":"Remove garage door","shared.robot_vacuums":"Robot vacuums","shared.add_vacuum":"Add vacuum","shared.choose_vacuum":"\u2014 Choose a robot vacuum \u2014","shared.vacuum_aria":"Robot vacuum","shared.remove_vacuum":"Remove robot vacuum","shared.broadcast_speakers":"Broadcast speakers","shared.tts_engine_label":"Voice engine (TTS)","shared.tts_engine_desc":"Used for voice broadcasts and doorbell quick replies. Auto prefers your default Home Assistant Assist pipeline.","shared.tts_engine_auto":"Auto (Home Assistant default)","shared.add_speaker":"Add speaker","shared.choose_speaker":"\u2014 Choose a speaker \u2014","shared.speaker_aria":"Broadcast speaker","shared.remove_speaker":"Remove broadcast speaker","shared.broadcast_phrases":"Quick broadcast phrases","shared.add_phrase":"Add phrase","shared.phrase_placeholder":"Enter a quick broadcast phrase\u2026","shared.phrase_aria":"Quick broadcast phrase","shared.remove_phrase":"Remove quick broadcast phrase","shared.calendars_subtitle":`Up to ${C.calendar_sources_max_records} calendars merged into the Activity card and Calendar app. Leave empty to auto-discover up to ${C.calendar_sources_max_records} Home Assistant calendars.`,"shared.add_calendar":"Add calendar","shared.choose_calendar":"\u2014 Choose a calendar \u2014","shared.empty_calendars":"No calendars configured yet.","shared.calendar_aria":"Calendar","shared.remove_calendar":"Remove calendar","shared.cameras_subtitle":"Doorbell ring sensors wake displays automatically with live two-way audio, monitoring, and quick replies.","shared.test_door_speaker_link":"Test door speaker","shared.camera_primary_hint":"Used for notifications with a camera snapshot and doorbell reply tests.","shared.add_camera":"Add camera","shared.doorbell_filter_label":"Doorbell audio filter","shared.doorbell_filter_desc":"Noise-reduction preset applied when listening to camera audio.","shared.doorbell_reply_phrases":"Doorbell quick replies","shared.doorbell_reply_placeholder":"Enter a quick doorbell reply\u2026","shared.doorbell_reply_aria":"Doorbell quick reply","shared.remove_doorbell_phrase":"Remove quick reply phrase","shared.preview_camera_aria":"Preview {camera}","shared.filter_strong":"Strong","shared.filter_light":"Light","shared.filter_off":"Off","shared.choose_camera":"\u2014 Choose a camera \u2014","shared.empty_cameras":"No cameras configured yet.","shared.camera_aria":"Camera","shared.remove_camera":"Remove camera","shared.camera_slot_primary":"Camera 1 (primary)","shared.camera_slot_n":"Camera {index}","shared.preview":"Preview","shared.preview_heading":"Preview: {entity}","shared.camera_preview_alt":"Camera preview","shared.cam_cap_rtsp":"RTSP","shared.cam_cap_mjpeg":"MJPEG","shared.cam_cap_snapshot":"Snapshot","shared.cam_cap_doorbell":"Doorbell","shared.cam_cap_label":"Label: {label}","shared.cam_cap_listen":"Listen","shared.cam_cap_talk":"Talk","shared.cam_cap_reply":"Reply","shared.cam_cap_unlock":"Unlock: {entity}","shared.cam_cfg_title":"Camera settings","shared.cam_cfg_label":"Display label","shared.cam_cfg_label_desc":"Short name shown on Latter displays (leave blank to use Home Assistant's name).","shared.cam_cfg_listen":"Show Listen button","shared.cam_cfg_listen_desc":"Allow monitoring camera audio from the camera view and doorbell popup.","shared.cam_cfg_talk":"Show Talk button","shared.cam_cfg_talk_desc":"Allow live two-way voice audio through this camera's speaker or backchannel.","shared.cam_cfg_talk_no_speaker_desc":"No paired speaker or two-way backchannel was auto-detected for this camera, but you can still enable Talk manually.","shared.cam_cfg_reply":"Show quick reply button","shared.cam_cfg_reply_desc":"Show quick spoken reply presets on the camera view and doorbell popup.","shared.cam_cfg_unlock":"Unlock / Open button","shared.cam_cfg_unlock_desc":"Optionally link a specific door lock or garage door to show an Unlock/Open button on this camera.","shared.cam_cfg_unlock_none":"None (hide button)","shared.area_pinned_subtitle":"Choose quick controls for the Pinned tab inside the Area control app on every Device.","shared.area_pinned_area_label":"Area","shared.area_pinned_add_placeholder":"\u2014 Choose an entity to pin \u2014","shared.area_pinned_add_btn":"Pin control","shared.area_pinned_empty":"No controls pinned for this Area. The Pinned tab stays hidden here until you pin one.","shared.area_pinned_no_areas":"No Areas with controllable entities found in Home Assistant.","shared.area_pinned_remove_aria":"Unpin {name}","shared.area_pinned_count":"{name} ({count} pinned)","shared.area_pinned_select_aria":"Area for pinned controls","shared.area_pinned_add_aria":"Entity to pin in Area","shared.colors_subtitle":`Shared ${T.custom_colors_max}-swatch accent library available across all Devices.`,"shared.add_color":"Add color","shared.delete_color_aria":"Delete color {name}","shared.empty_colors":"No custom colors saved yet.","remotes.controls_subtitle":"TV, streamer, or receiver entities controlled from the Remote screen.","remotes.add_remote":"Add remote","remotes.choose_remote":"\u2014 Choose a remote or media player \u2014","remotes.empty_remotes":"No remote controls configured yet.","remotes.remote_aria":"Remote or media player","remotes.remove_remote":"Remove remote","remotes.slot_primary":"Slot 1 (primary power target)","remotes.slot_n":"Slot {index}","remotes.overrides_subtitle":"Redirects volume buttons when audio plays through an external AV receiver or soundbar.","remotes.add_override":"Add override","remotes.when_playing_on":"When audio plays on","remotes.speaker_aria":"Speaker","remotes.choose_speaker":"\u2014 Choose a speaker \u2014","remotes.change_volume_on":"Change the volume on","remotes.volume_target_aria":"Volume target","remotes.choose_volume_target":"\u2014 Choose a volume target \u2014","remotes.remove_override_aria":"Remove volume override","remotes.empty_overrides":"No volume overrides configured.","remotes.groups_subtitle":"Bind sets of remotes to Home Assistant Areas or specific Devices.","remotes.add_group":"Add group","remotes.group_name":"Group name","remotes.group_name_placeholder":"e.g. Living Area TV","remotes.loads_in_area":"Loads in Area","remotes.area_aria":"Area","remotes.no_area_option":"No Area (assign to Devices only)","remotes.delete_group_aria":"Delete remote group {name}","remotes.group_remotes_label":"Remote controls","remotes.primary_badge":"\u2605 Primary: {name}","remotes.numbered_badge":"#{index}: {name}","remotes.add_badge":"+ {name}","remotes.add_remotes_first":"Add remote controls first.","remotes.empty_groups":"No remote groups yet.","groups.card_title":"Group presets & custom groups","groups.card_subtitle":"Shared baselines that stay synced to assigned Devices.","groups.create_group":"Create group","groups.group_name":"Group name","groups.group_name_placeholder":"e.g. Guest suites","groups.description_optional":"Description (optional)","groups.description_placeholder":"Optional description","groups.copy_from_aria":"Copy settings from Device","groups.start_from_defaults":"Start from default settings","groups.copy_from_prefix":"Copy from: {title}","groups.members_one":"1 Device","groups.members_many":"{count} Devices","groups.scope_display_chip":"Display","groups.scope_interface_chip":"Interface","groups.view_devices":"View Devices","groups.view_devices_aria":"View Devices in {name}","groups.reset_preset":"Reset preset","groups.reset_preset_aria":"Reset preset for {name}","groups.reset_preset_toast":'Reset "{name}" to preset defaults',"groups.delete_group_aria":"Delete group {name}","groups.devices_list_meta":"Devices: {names}","groups.no_devices_assigned":"No Devices assigned","groups.empty_groups":"No Device groups configured.","groups.custom_summary_title":"Custom (individual settings)","groups.custom_summary_desc":"Devices move to Custom automatically when a power, wake, or opted-in group setting diverges from their group baseline.","groups.detached_toast":'Detached "{title}" to Custom (individual settings)',"groups.detached_many_toast":"Applied changes ({count} Devices switched to Custom)","groups.baseline_settings":"Baseline settings","groups.section_power_wake":"Power & wake","groups.section_display":"Display","groups.section_interface":"Interface & shortcuts","groups.for_group_aria":"{label} for {group}","groups.remote_match_area":"Follow the active Area","groups.remote_group_prefix":"Group: {name}","groups.remote_all_system":"All System remotes","groups.dock_baseline_desc_one":"Baseline holds 1 shortcut (captures from source Device below).","groups.dock_baseline_desc_many":"Baseline holds {count} shortcuts (captures from source Device below).","groups.copy_dock":"Copy dock","groups.pinned_baseline_desc_one":"Baseline holds 1 shortcut (captures from source Device below).","groups.pinned_baseline_desc_many":"Baseline holds {count} shortcuts (captures from source Device below).","groups.copy_pinned":"Copy pinned","groups.clocks_baseline_desc_one":"Baseline holds 1 zone (captures from source Device below).","groups.clocks_baseline_desc_many":"Baseline holds {count} zones (captures from source Device below).","groups.copy_clocks":"Copy clocks","groups.speakers_baseline_desc_one":"Baseline targets 1 broadcast speaker (captures from source Device below).","groups.speakers_baseline_desc_many":"Baseline targets {count} broadcast speakers (captures from source Device below).","groups.speakers_baseline_desc_all":"Baseline targets all System broadcast speakers (captures from source Device below).","groups.copy_speakers":"Copy speakers","groups.cameras_baseline_desc_one":"Baseline holds 1 visible camera (captures from source Device below).","groups.cameras_baseline_desc_many":"Baseline holds {count} visible cameras (captures from source Device below).","groups.cameras_baseline_desc_all":"Baseline follows all System cameras (captures from source Device below).","groups.copy_cameras":"Copy cameras","groups.copy_from_device":"Copy from Device","groups.source_device":"Source Device","groups.source_device_desc":"Replaces this group's active baseline scope with an existing Device's settings.","groups.copy_into_aria":"Copy settings into {name}","groups.copy_settings":"Copy settings","groups.confirm_copy_title":'Copy settings into "{group}"?',"groups.confirm_copy_body":'Updates the "{group}" baseline from "{device}" and syncs all assigned Devices.',"groups.confirm_copy_list_body":'Copies {listLabel} from "{device}" into the "{group}" baseline and syncs assigned Devices.',"groups.confirm_copy_confirm":"Copy into baseline","groups.include_display":"Include display settings","groups.include_display_desc":"Sync wallpapers, screensaver style, accent color, glass style, and visual profile.","groups.include_interface":"Include interface & shortcuts","groups.include_interface_desc":"Sync start screen, App Dock, pinned shortcuts, hub categories, and access policies.","batch.title":"Batch controls","batch.subtitle":"One-time staged bulk edits across any set of Devices without changing group baselines.","batch.target_filter_aria":"Target Devices for batch controls","batch.category_filter_aria":"Filter batch controls by category","batch.all_latter_devices":"All Latter Devices","batch.online_devices":"Online Devices","batch.roaming_devices":"Roaming Devices","batch.stationary_devices":"Stationary Devices","batch.all_categories":"All categories","batch.cat_display":"Display","batch.cat_interface":"Interface","batch.cat_audio":"Audio","batch.cat_power":"Power","batch.cat_presence":"Presence","batch.cat_system":"System","batch.sub_brightness":"Brightness","batch.sub_screensaver":"Screensaver","batch.sub_colors_wallpapers":"Colors & wallpapers","batch.sub_voice_visuals":"Voice assistant","batch.sub_home_screen":"Home screen","batch.sub_clock_time":"Time & clock","batch.sub_calendar":"Calendar","batch.sub_music":"Music","batch.sub_cameras":"Cameras","batch.sub_weather_sky":"Sky & weather","batch.sub_apps_launchers":"Apps & launchers","batch.sub_voice_assistant":"Voice assistant","batch.sub_wake_word_sensitivity":"Wake word sensitivity","batch.sub_sound_playback":"Sound & playback","batch.sub_sleep_wake":"Sleep & wake","batch.sub_dnd_notifications":"Do not disturb & notifications","batch.sub_bedtime":"Bedtime mode","batch.sub_area_tracking":"Area tracking","batch.sub_security":"Security","batch.staged_count":"{count} staged","batch.staged_badge":"Staged","batch.mixed_badge":"Mixed","batch.mixed_pill_suffix":"{label} (mixed)","batch.mixed_hint":"Target Devices currently have different values \u2014 choose a value to stage across all targets.","batch.screensaver_auto_brightness_hint":"Auto dims proportionally from active brightness","batch.row_meta_one":"{section} \u2022 1 Device","batch.row_meta_many":"{section} \u2022 {count} Devices","batch.detachment_note_one":"1 grouped Device will switch to Custom if staged settings diverge from its group baseline.","batch.detachment_note_many":"{count} grouped Devices will switch to Custom if staged settings diverge from their group baselines.","batch.apply_to_n":"Apply to {count} Devices","batch.apply_to_one":"Apply to 1 Device","batch.applied_to_n":"Applied staged changes to {count} Devices","batch.applied_to_one":"Applied staged changes to 1 Device","batch.reset_staged":"Reset","batch.no_targets":"No Devices match the selected filter.","batch.empty_all":"No Latter Devices added yet.","batch.empty_target":"No Latter Devices currently match {target}.","batch.empty_category":"No batch controls match this category.","batch.target_summary":"Target ({count}): {names}","batch.copy_lists_title":"Copy multi-item lists","batch.template_device":"Template Device","batch.template_device_desc":"Copies App Dock, pinned shortcuts, or world clocks to {target}.","batch.push_dock":"Push App Dock","batch.push_pinned":"Push pinned shortcuts","batch.push_clocks":"Push world clocks","batch.confirm_push_list_title":"Push {listLabel} to {target}?","batch.confirm_push_list_body":'Replaces {listLabel} on matching Devices using "{device}" as the template.',"batch.confirm_push_list_confirm":"Push list","presence_sys.area_card_subtitle":"Configures Area presence sensors, Bluetooth boundaries, and ambient light calibration.","presence_sys.mode_weighted":"Weighted (BLE and sensors)","presence_sys.mode_any_or":"Either (BLE or a sensor)","presence_sys.mode_ble_only":"BLE only","presence_sys.mode_both":"Both (BLE and a sensor)","presence_sys.mode_sensor_only":"Sensors only (ignore BLE)","presence_sys.sensor_only_mode_warning":"This Area has no BLE proxy or signature \u2014 BLE-only modes will stay clear until calibrated.","presence_sys.ambient_light_only_meta":"Ambient light sensor only","presence_sys.other_areas_drawer":"Other Areas without sensors or proxies ({count})","presence_sys.occupied_sensor":"Occupied (sensor)","presence_sys.empty":"Empty","presence_sys.ble_dbm":"BLE {rssi} dBm{distance}","presence_sys.signature_match":"signature match","presence_sys.active_sensors_one":"1 active sensor","presence_sys.active_sensors_many":"{count} active sensors","presence_sys.clear_sensors_one":"1 sensor clear","presence_sys.clear_sensors_many":"{count} sensors clear","presence_sys.unavailable_sensors_one":"1 sensor unavailable","presence_sys.unavailable_sensors_many":"{count} sensors unavailable","presence_sys.calibrated_meta":"calibrated {when} ({samples} samples)","presence_sys.calibrate_hint":"Calibrate with a carried Device to detect BLE presence here","presence_sys.clear_signature":"Clear signature","presence_sys.clear_signature_aria":"Clear signature for {area}","presence_sys.calibrate":"Calibrate","presence_sys.occupied_chip":"Occupied \u2022 {confidence}","presence_sys.clear_chip":"Clear","presence_sys.signature_proxies_one":"Signature (1 proxy)","presence_sys.signature_proxies_many":"Signature ({count} proxies)","presence_sys.signature_spots_proxies":"Signature ({spots} spots \u2022 {proxies} proxies)","presence_sys.presence_mode":"Presence mode","presence_sys.presence_mode_aria":"Presence mode for {area}","presence_sys.sensor_threshold_drawer":"Occupancy & sensor settings","presence_sys.occupancy_and_ambient_drawer":"Occupancy & ambient light settings","presence_sys.ambient_only_drawer":"Ambient light settings","presence_sys.subsection_occupancy":"Occupancy detection","presence_sys.subsection_ambient_light":"Ambient light","presence_sys.subsection_climate":"Climate sensors","presence_sys.area_sensors_drawer":"Occupancy, ambient light & climate settings","presence_sys.climate_only_drawer":"Climate sensor settings","presence_sys.climate_temp_sensor":"Temperature sensor","presence_sys.climate_temp_aria":"Temperature sensor for {area}","presence_sys.climate_temp_desc":"Auto prefers Home Assistant's Area temperature sensor, then picks the best ambient indoor sensor.","presence_sys.climate_temp_disabled":"None (hide temperature)","presence_sys.climate_humidity_sensor":"Humidity sensor","presence_sys.climate_humidity_aria":"Humidity sensor for {area}","presence_sys.climate_humidity_desc":"Auto prefers Home Assistant's Area humidity sensor, then picks the best ambient indoor sensor.","presence_sys.climate_humidity_disabled":"None (hide humidity)","presence_sys.climate_sensor_auto":"Auto ({sensor})","presence_sys.climate_sensor_auto_none":"Auto (none detected)","presence_sys.occupied_at":"Occupied at","presence_sys.occupied_at_weighted_desc":"Area counts as occupied when combined Bluetooth and motion or occupancy signals reach this threshold.","presence_sys.occupied_at_other_desc":"Used only in Weighted mode.","presence_sys.sensors_that_count":"Sensors that count","presence_sys.sensors_selected_desc":"{selected} of {total} selected.","presence_sys.sensors_all_desc":"None selected: all occupancy, motion, and door sensors in this Area count.","presence_sys.sensors_group_aria":"Sensors that count in {area}","presence_sys.calibrate_all_lux":"Auto-calibrate ambient light","presence_sys.lux_chip":"{lux} {unit} ({level}%)","presence_sys.ambient_sensor":"Ambient light sensor","presence_sys.ambient_sensor_aria":"Ambient light sensor for {area}","presence_sys.ambient_sensor_desc":"Drives smooth screen dimming for Devices in this Area whose Auto brightness mode is Ambient light.","presence_sys.ambient_sensor_average_desc":"Normalizes each available sensor in this Area on its own calibrated range, then averages their ambient level.","presence_sys.ambient_sensor_disabled_desc":"Devices in Ambient light mode fall back to Sun synchronized while in this Area.","presence_sys.ambient_sensor_auto":"Auto ({sensor})","presence_sys.ambient_sensor_auto_none":"Auto (none detected)","presence_sys.ambient_sensor_average":"Average all in Area ({count} sensors)","presence_sys.ambient_group_area":"In this Area","presence_sys.ambient_group_other":"Other Areas & System","presence_sys.ambient_sensor_unavailable":"unavailable","presence_sys.ambient_sensor_disabled":"None (use schedule fallback)","presence_sys.ambient_range_label":"Ambient light range","presence_sys.ambient_calibrated_chip":"Calibrated","presence_sys.ambient_default_range_chip":"Default range","presence_sys.ambient_dark_lux":"Dark floor ({unit})","presence_sys.ambient_bright_lux":"Bright ceiling ({unit})","presence_sys.ambient_curve_summary":"0% dark at \u2264 {dark} {unit} \xB7 50% midpoint at {mid} {unit} \xB7 100% bright at \u2265 {bright} {unit}.","presence_sys.ambient_calibration_desc":"Auto-calibrate learns a 7-day range from Home Assistant, or adjust bounds manually.","presence_sys.ambient_calibration_average_desc":"Auto-calibrate learns each sensor's 7-day range. Pick one sensor above to adjust bounds manually.","presence_sys.calibrate_lux_btn":"Auto-calibrate","presence_sys.calibrating_lux":"Calibrating\u2026","presence_sys.lux_bounds_error":"Dark floor must be lower than bright ceiling.","presence_sys.calibrate_lux_done":"Calibrated ambient light for {count} Areas.","presence_sys.calibrate_lux_done_skipped":"Calibrated ambient light for {count} Areas ({skipped} skipped: {areas}).","presence_sys.calibrate_lux_one_done":"Calibrated {area}: {dark}\u2013{bright} {unit}.","presence_sys.calibrate_lux_one_done_skipped":"Calibrated {area}: {dark}\u2013{bright} {unit} ({skipped} skipped: {areas}).","presence_sys.no_area_sensors":"This Area has no occupancy, motion, or door sensors.","presence_sys.empty_areas":"No Home Assistant Areas, Bluetooth proxies, or occupancy sensors found yet.","presence_sys.calibration_subtitle":"Carry a tracked Device into an Area to check Bluetooth proxy signal levels or save an Area signature.","presence_sys.pause_stream":"Pause stream","presence_sys.resume_stream":"Resume stream","presence_sys.open_discovered":"View discovered Devices","presence_sys.empty_ble_devices":"No Devices currently have Bluetooth Area tracking enabled. Turn on Track Area with BLE proxies on a portable Device, or adopt a phone or tag under Discovered Devices.","presence_sys.handoff_ready":"Ready to calibrate {area} \u2014 carry {device} into {area} and select Calibrate Area.","presence_sys.your_device":"your Device","presence_sys.this_device":"this Device","presence_sys.this_area":"this Area","presence_sys.carried_device":"Carried Device","presence_sys.carried_device_desc":"Choose the actively tracked Device or BLE tag you are holding.","presence_sys.live_signal_active":"Live BLE signal active \u2014 currently detected in ","presence_sys.packets_observed":" ({count} packets observed).","presence_sys.quiet_stream_paused":"Live BLE stream is paused. Select Resume stream to check readings from {device} before calibrating.","presence_sys.quiet_no_proxies":"No active Bluetooth proxies found. Bring an ESPHome Bluetooth proxy or Home Assistant Bluetooth adapter online first.","presence_sys.quiet_sleeping":"{device} is sleeping with its Bluetooth beacon off. Wake it and wait for Wi-Fi to reconnect.","presence_sys.quiet_offline":"{device} is offline. Power it on and check its Wi-Fi connection before calibrating.","presence_sys.quiet_plugged_in":"{device} is plugged in with BLE beacon mode set to {mode}. Unplug it, or switch BLE beacon mode to Always in Presence settings.","presence_sys.quiet_screen_off_handheld":"{device}'s screen is off and BLE beacon mode ({mode}) pauses the beacon. Wake or pick it up to calibrate.","presence_sys.quiet_screen_off_burst":"{device}'s screen is off and using slower standby BLE bursts ({mode}). Wake or pick it up for faster readings.","presence_sys.quiet_roaming_general":"No live BLE signal from {device} in 12 seconds. Wake it, unplug it, or move closer to a Bluetooth proxy.","presence_sys.quiet_always_on_general":"No live BLE signal from {device} in 12 seconds. Wait a moment or move closer to a Bluetooth proxy.","presence_sys.quiet_companion_off":"{device}'s Companion App BLE transmitter is {state}. Turn on the BLE Transmitter sensor in the Home Assistant Companion App.","presence_sys.quiet_companion_low_power":"No live BLE signal from {device} in 12 seconds. Keep the phone awake or raise transmit power in the Companion App.","presence_sys.quiet_phone_general":"No live BLE signal from {device} in 12 seconds. Unlock the phone, enable the Companion App BLE transmitter, and move closer to a proxy.","presence_sys.quiet_tag_general":"No live BLE signal from {device} in 12 seconds. Check its battery, wake or move it, and stand closer to a proxy.","presence_sys.standing_in_area":"Standing in Area","presence_sys.cal_desc_no_areas":"Create at least one Home Assistant Area before saving a Bluetooth signature.","presence_sys.cal_desc_add_spot":"Adds another standing spot ({spots} of {max} saved, {count} proxies) for {area} to cover Area corners and body orientation.","presence_sys.cal_desc_proxyless":"Saves readings from nearby Bluetooth proxies so {area} can detect presence even without its own proxy.","presence_sys.cal_desc_new":"Saves Bluetooth signal strengths from nearby proxies while you stand in {area} for more accurate Area boundaries.","presence_sys.suffix_saved":" (signature saved)","presence_sys.suffix_spots":" ({spots} spots)","presence_sys.suffix_no_proxy":" (no BLE proxy)","presence_sys.no_ha_areas_option":"No Home Assistant Areas configured","presence_sys.calibrate_area_btn":"Calibrate Area","presence_sys.add_spot_btn":"Add spot","presence_sys.nearby_proxies":"Nearby Bluetooth proxies","presence_sys.unassigned_proxy":"Unassigned proxy","presence_sys.assign_area_in_ha":"Assign Area in Home Assistant","presence_sys.active_winner":"Active winner","presence_sys.low_rate_chip":"Low scan rate","presence_sys.stale_suffix":" (stale)","presence_sys.rate_suffix":" \u2022 {rate} Hz","presence_sys.trim_suffix":" \u2022 trim {offset}","presence_sys.antenna_trim":"Antenna trim","presence_sys.antenna_trim_help":"Raw {raw} \u2022 Offset {offset} \u2014 adjust only if this proxy consistently reads stronger or weaker across every Area.","presence_sys.minus_one_db":"-1 dB","presence_sys.minus_one_db_aria":"-1 dB antenna trim for {proxy}","presence_sys.plus_one_db":"+1 dB","presence_sys.plus_one_db_aria":"+1 dB antenna trim for {proxy}","presence_sys.reset_trim_aria":"Reset antenna trim for {proxy}","presence_sys.empty_survey":"No Bluetooth proxy readings yet for this Device.","presence_sys.advanced_subtitle":"System-wide away timeout, maximum detection distance, movement smoothing, and wall signal drop-off.","presence_sys.away_timeout":"Away timeout","presence_sys.away_timeout_desc":"Seconds without any Bluetooth packet before a tracked tag or offline Device is marked Away.","presence_sys.max_radius":"Maximum Area radius","presence_sys.max_radius_desc":"Ignores Bluetooth proxies farther than this distance in meters so outdoor signals do not claim indoor Areas.","presence_sys.max_radius_ft":"Maximum Area radius (ft)","presence_sys.max_radius_ft_desc":"Ignores Bluetooth proxies farther than this distance in feet so outdoor signals do not claim indoor Areas.","presence_sys.max_speed":"Maximum movement speed","presence_sys.max_speed_desc":"Smooths sudden signal drops that would imply movement faster than this speed in meters per second.","presence_sys.max_speed_fps":"Maximum movement speed (ft/s)","presence_sys.max_speed_fps_desc":"Smooths sudden signal drops that would imply movement faster than this speed in feet per second.","presence_sys.attenuation":"Wall signal drop-off","presence_sys.attenuation_desc":"Controls how quickly Bluetooth signal fades through walls (higher = stronger wall loss; default 2.2).","tools_sys.announce_subtitle":"Send a Screen notification or Voice broadcast to all Devices, occupied Areas, or one display.","tools_sys.announce_mode_aria":"Message type","tools_sys.screen_notification":"Screen notification","tools_sys.voice_broadcast":"Voice broadcast","tools_sys.configure_broadcast_speakers":"Configure broadcast speakers","tools_sys.target_label":"Target","tools_sys.all_displays":"All Latter displays","tools_sys.all_broadcast_speakers":"All broadcast speakers","tools_sys.occupied_areas_only":"Occupied Areas only","tools_sys.device_prefix":"Device: {title}","tools_sys.notification_title":"Notification title","tools_sys.notification_title_placeholder":"e.g. Front gate","tools_sys.priority":"Priority","tools_sys.priority_normal":"Normal","tools_sys.priority_warning":"Warning","tools_sys.priority_critical":"Critical","tools_sys.include_camera":"Include primary camera","tools_sys.message":"Message","tools_sys.message_placeholder":"Message to display or speak\u2026","tools_sys.send_now":"Send now","tools_sys.doorbell_subtitle":"Test push-to-talk spoken replies through Camera 1's paired door speaker.","tools_sys.source_device":"Source Device","tools_sys.source_device_desc":"Device used to send the test reply.","tools_sys.no_latter_devices":"\u2014 No Latter Devices \u2014","tools_sys.test_door_reply":"Test door speaker reply","tools_sys.doorbell_desc_no_cam":"Add a camera with a paired door speaker in Shared entities first to test spoken replies.","tools_sys.doorbell_desc_no_dev":"Add at least one Latter Device first to send push-to-talk test replies.","tools_sys.doorbell_desc_ready":"Plays a short spoken phrase on Camera 1's paired door speaker ({camera}).","tools_sys.doorbell_reply_placeholder":"Testing Latter doorbell audio.","tools_sys.play_door_speaker":"Play on door speaker","tools_sys.logs_filter_aria":"Filter diagnostic logs","tools_sys.logs_all":"All events","tools_sys.logs_studio":"Latter Studio","tools_sys.logs_errors":"Warnings & errors","tools_sys.refresh_logs":"Refresh logs","tools_sys.copy_logs":"Copy logs","tools_sys.clear_logs":"Clear logs","tools_sys.logs_output_aria":"System and Device logs","tools_sys.backup_subtitle":"Export or restore System and Device settings as JSON (PINs and keys are not included).","tools_sys.export_scope":"Export scope","tools_sys.entire_system":"Entire System + all Devices","tools_sys.restore_from_backup":"Restore from backup","tools_sys.target_device_restore":"Target Device (for single-Device backups)","tools_sys.auto_system_backup":"\u2014 Automatic (System backup) \u2014","tools_sys.security_signing_subtitle":"System default security PIN and media link signing key.","tools_sys.system_pin_label":"System security PIN","tools_sys.system_pin_desc":`Default ${C.pin_min_digits}-to-${C.pin_max_digits}-digit PIN used when a Device requires a PIN for locks, garages, alarms, or on-device settings.`,"tools_sys.pin_replace_placeholder":"Enter new PIN to replace\u2026","tools_sys.pin_digits_placeholder":`${C.pin_min_digits} to ${C.pin_max_digits} digits`,"tools_sys.save_pin":"Save PIN","tools_sys.clear_pin":"Clear PIN","tools_sys.signing_key_label":"Media link signing key","tools_sys.signing_key_desc":"Refreshes the private key securing camera, wallpaper, and doorbell audio links; connected Devices update automatically.","tools_sys.rotate_signing_key":"Rotate signing key","dialogs.app_pinned":"Pinned app","dialogs.app_home_hub":"Home hub","dialogs.app_cameras":"Cameras","dialogs.app_area":"Area control","dialogs.app_music":"Music","dialogs.music_album_art_style_desc":"Choose how album artwork fits on the Now playing screen.","dialogs.music_overlay_style_desc":"Choose whether song details and controls hide automatically over artwork.","dialogs.music_auto_open_desc":"Open Music when playback starts on this Device's default music speaker. Wakes from screensaver outside Bedtime mode; stays silent when the screen is off.","dialogs.configure_music_speaker":"Configure music speaker","dialogs.app_remote":"Remote control","dialogs.app_weather":"Sky & weather","dialogs.app_time":"Time","dialogs.weather_bg_label":"Live weather background","dialogs.weather_bg_desc":"Show the live animated weather sky inside the Sky & weather app. Turn off to use this Device's wallpaper instead.","dialogs.app_calendar":"Calendar","dialogs.app_clock":"Clock face","dialogs.app_tools":"Tools","dialogs.app_games":"Games","dialogs.pinned_label":"Pinned shortcuts","dialogs.pinned_desc":"Build custom tile pages for this Device's Pinned app. Drag tiles or use Arrow keys to move, Shift+Arrow to resize, and drag onto a page tab to move between pages.","dialogs.pinned_toolbar_aria":"Selected tile actions","dialogs.pinned_toolbar_move_page":"Move to page","dialogs.pinned_toolbar_selected":"Selected: {item}","dialogs.pinned_page_slot":"Page {page}","dialogs.pinned_pages_aria":"Pinned pages","dialogs.pinned_add_page":"Add page","dialogs.pinned_delete_page":"Delete page","dialogs.pinned_grid_dims":"{cols} \xD7 {rows} grid","dialogs.pinned_screen_dims":"{width} \xD7 {height} px display","dialogs.pinned_screen_dims_round":"{width} \xD7 {height} px round display","dialogs.pinned_page_title_label":"Page title","dialogs.pinned_page_title_placeholder":"Pinned","dialogs.pinned_reflow_notice":"Some tiles were arranged for another grid size and will auto-reflow on this {cols} \xD7 {rows} display.","dialogs.pinned_pack_to_grid":"Pack to this grid","dialogs.pinned_packed_status":"Packed pinned tiles to this grid","dialogs.pinned_grid_aria":"Pinned tile grid for {page}","dialogs.pinned_add_cell_aria":"Add tile at row {row}, column {col}","dialogs.pinned_resize_tile":"Resize tile","dialogs.pinned_tile_aria":"{title}, row {row} column {col}, {colSpan} by {rowSpan}. Arrow keys move, Shift and arrow keys resize, Enter edits, Delete removes.","dialogs.pinned_moved_status":"Moved {item} to row {row}, column {col}","dialogs.pinned_moved_page_status":"Moved {item} to {page}","dialogs.pinned_resized_status":"Resized {item} to {colSpan} by {rowSpan}","dialogs.pinned_removed_status":"Removed {item}","dialogs.pinned_duplicated_status":"Duplicated {item}","dialogs.pinned_reorder_page_aria":"Reorder page","dialogs.pinned_move_page_prev":"Move page left","dialogs.pinned_move_page_next":"Move page right","dialogs.pinned_page_moved_status":"Moved {page} to position {position}","dialogs.pinned_copy_from_label":"Copy from Device","dialogs.pinned_copy_from_aria":"Source Device for pinned layout copy","dialogs.pinned_copy_device_option_one":"{name} (1 tile)","dialogs.pinned_copy_device_option_many":"{name} ({count} tiles)","dialogs.pinned_copy_layout_btn":"Copy layout","dialogs.pinned_copied_status":"Copied pinned layout from {device}","dialogs.pinned_copy_failed":"Could not copy pinned layout","dialogs.pinned_add_tile":"Add tile","dialogs.pinned_tile_count":"{count} of {max} tiles","dialogs.pinned_confirm_badge_title":"Requires confirmation tap","dialogs.pinned_confirm_required":"Confirmation required","dialogs.pinned_empty":"No pinned tiles configured yet. The Pinned icon stays hidden on the App Dock until you add at least one tile.","dialogs.home_cats_label":"Home categories","dialogs.home_cats_desc":"Toggle and reorder categories shown in the Home hub. The first available category opens by default; categories with no configured entity are not displayed.","dialogs.broadcast_speakers_label":"Broadcast speakers","dialogs.broadcast_speakers_desc":"Choose which System broadcast speakers this Device announces to. The calling Device's own speaker and displays in Bedtime mode are skipped automatically.","dialogs.broadcast_speakers_empty_system":"No broadcast speakers configured in System shared entities yet.","dialogs.camera_pinned_label":"Pinned camera","dialogs.camera_pinned_desc":"Adds a dedicated tab in the Cameras app for one-tap access to this camera.","dialogs.camera_pinned_none":"None","dialogs.camera_default_pinned_option":"Pinned ({camera})","dialogs.camera_default_view_desc":"Layout shown when opening the Cameras app.","dialogs.camera_framing_desc":"Show the full frame uncropped or fill the display.","dialogs.camera_carousel_interval_desc":"How often Carousel advances to the next camera.","dialogs.camera_stream_mode_desc":"Balances live video frame rate against network bandwidth and battery.","dialogs.camera_hud_timeout_desc":"How long the single-camera overlay controls stay visible after your last tap.","dialogs.camera_doorbell_popup_desc":"Choose whether doorbell rings open a still snapshot or live video.","dialogs.camera_visible_label":"Visible cameras","dialogs.camera_visible_desc":"Toggle and reorder cameras shown in the Cameras app on this Device. Leave all enabled to follow Shared entities automatically.","dialogs.camera_carousel_label":"Carousel cameras","dialogs.camera_carousel_desc":"Choose and reorder which visible cameras rotate in Carousel view.","dialogs.cameras_empty_system":"No cameras configured in Shared entities yet.","dialogs.area_cats_label":"Area categories","dialogs.area_cats_desc":"Toggle and reorder categories shown on the Area screen. The first available category opens by default; categories with no entities in the active Area are not displayed.","dialogs.nav_bar_overflow_desc":"Choose whether overflowing app bars (Area control and Home hub) scroll horizontally or collapse extra tabs into a More grid.","dialogs.manage_area_pinned":"Manage Area pinned controls","dialogs.remote_group_label":"Remote control scope","dialogs.remote_group_desc":"Choose which remotes appear on this Device's Remote screen.","dialogs.remote_follow_area":"Follow the active Area","dialogs.remote_group_option":"Group: {name}","dialogs.remote_all_system":"All System remotes","dialogs.remote_missing_group":"Missing group ({id})","dialogs.manage_remote_groups":"Manage remote groups","dialogs.local_clock_label":"Local clock label","dialogs.local_clock_desc":"Optional custom label shown above local time on the Clock tab.","dialogs.optional_label_placeholder":"Optional label\u2026","dialogs.show_utc_label":"Show UTC clock","dialogs.show_utc_desc":"Pin a live 24-hour UTC reference row to this Device's Clock tab.","dialogs.world_clocks_label":"World clocks","dialogs.world_clocks_desc":`Configure up to ${C.world_clocks_max} custom-labeled time zones (UTC-12:00 to UTC+14:00) shown on this Device's Clock tab.`,"dialogs.world_clocks_aria":"Configured world clocks","dialogs.world_clock_city_label":"World clock {index} city label","dialogs.world_clock_zone_label":"World clock {index} time zone","dialogs.city_label_placeholder":"Enter city or label\u2026","dialogs.new_city_label":"New city label","dialogs.add_time_zone":"Add time zone","dialogs.max_world_clocks":`Maximum ${C.world_clocks_max} world clocks added`,"dialogs.select_tz_placeholder":"Select a time zone (UTC-12 to UTC+14)\u2026","dialogs.toast_enter_city":"Enter a city or label for this world clock","dialogs.toast_select_tz":"Select a time zone for this world clock","dialogs.toast_dup_world_clock":"That world clock is already added","dialogs.toast_city_empty":"City label cannot be empty","dialogs.calendar_lookahead_label":"Overview lookahead","dialogs.calendar_default_tab_desc":"Initial view shown when opening the Calendar app from the App Dock.","dialogs.music_default_tab_desc":"Initial view shown when opening the Music app from the App Dock.","dialogs.show_clock_seconds_desc":"Show seconds on eligible clock faces (turning off pauses smooth sweeping on Chronograph and Hybrid ring).","dialogs.clock_show_weather_desc":"Show compact live temperature and condition on eligible clock faces.","dialogs.clock_show_alarm_desc":"Show the next armed alarm time on eligible clock faces (and a muted indicator during Bedtime mode).","dialogs.calendar_lookahead_desc":"Number of upcoming days shown on the Overview tab (days with no events are omitted).","dialogs.calendar_week_start_label":"Start week on","dialogs.calendar_week_start_desc":"First column shown in Week and Month views.","dialogs.tools_label":"Tools","dialogs.tools_desc":"Toggle and reorder utilities shown in the Tools launcher.","dialogs.games_label":"Games","dialogs.games_desc":"Toggle and reorder games shown in the Games launcher.","dialogs.sc_edit_dock":"Edit custom dock shortcut","dialogs.sc_edit_pinned":"Edit pinned shortcut","dialogs.sc_add_dock":"Add custom dock shortcut","dialogs.sc_add_pinned":"Add pinned shortcut","dialogs.sc_type_aria":"Shortcut type","dialogs.sc_tab_subpage":"Subpage","dialogs.sc_tab_app_page":"App or page","dialogs.sc_tab_entity":"Home Assistant entity","dialogs.sc_tab_page":"Page jump","dialogs.sc_target_subpage":"Target subpage","dialogs.sc_target_app_page":"Target app or subpage","dialogs.sc_target_page_label":"Target page","dialogs.page_jump_needs_two_pages":"Add a second page to link between pages.","dialogs.sc_page_jump_meta":"Page {page}","dialogs.sc_page_jump_titled_meta":"Page {page} \xB7 {title}","dialogs.sc_domain_filter":"Domain filter","dialogs.sc_all_domains":"All domains","dialogs.shortcut_entity_label":"Entity","dialogs.sc_action_label":"Action","dialogs.sc_confirm_label":"Confirm before running","dialogs.sc_confirm_dock_desc":"Shows a confirmation prompt before running this action from the App Dock.","dialogs.sc_confirm_pinned_desc":"Require a confirmation tap instead of running immediately on a single tap.","dialogs.sc_custom_label":"Custom label (optional)","dialogs.sc_default_shortcut":"Shortcut","dialogs.sc_default_entity_action":"Entity action","dialogs.sc_icon_label":"Icon (optional)","dialogs.sc_icon_search_placeholder":"Search {total} icons or tags (e.g. lamp, ac, pet, goodnight)\u2026","dialogs.sc_icon_selected":"Selected: {icon}","dialogs.sc_icon_default":"Default: {icon}","dialogs.sc_icon_no_matches":"No matching icons \u2014 try another keyword","dialogs.sc_icon_showing_subset":"Showing {shown} of {total} matches","dialogs.sc_icon_matches_one":"1 matching icon","dialogs.sc_icon_matches_many":"{count} matching icons","dialogs.sc_icon_popular":"Showing popular icons ({total} searchable)","dialogs.sc_icon_popular_filtered":"Showing popular {style} icons ({total} searchable)","dialogs.sc_icon_style_aria":"Icon weight filter","dialogs.sc_icon_style_all":"All","dialogs.sc_icon_style_solid":"Solid","dialogs.sc_icon_style_outline":"Outline","dialogs.sc_mdi_group_aria":"Material Design Icons","dialogs.sc_badge_style_label":"Icon style","dialogs.sc_badge_style_glass":"Frosted glass","dialogs.sc_badge_style_inverted":"Inverted badge","dialogs.sc_accent_label":"Accent color","dialogs.sc_accent_default":"Default","dialogs.sc_accent_primary":"Theme","dialogs.sc_accent_gold":"Amber","dialogs.sc_accent_green":"Green","dialogs.sc_accent_red":"Red","dialogs.sc_accent_orange":"Orange","dialogs.sc_accent_custom_label":"Custom color","dialogs.sc_accent_custom_picker_aria":"Custom accent color picker","dialogs.sc_accent_custom_hex_aria":"Custom accent hex color","dialogs.sc_tile_layout_label":"Tile layout","dialogs.sc_tile_size_label":"Tile size","dialogs.sc_tile_size_aria":"Choose tile size up to {cols} by {rows}","dialogs.sc_tile_size_cell_aria":"{cols} by {rows}","dialogs.sc_tile_size_badge":"{cols} \xD7 {rows}","dialogs.sc_span_reflow_hint":"This size will move the tile to the next open space.","dialogs.sc_page_label":"Page","dialogs.sc_page_titled_option":"Page {page} \u2014 {title}","dialogs.sc_page_new_option":"+ New page","dialogs.cw_title":"Add a custom color","dialogs.cw_color_aria":"Color","dialogs.cw_hex_aria":"Hex color","dialogs.cw_name_label":"Name","dialogs.cw_name_placeholder":"e.g. Sunset coral","dialogs.ble_title":"Add a BLE tag","dialogs.ble_body":"A phone, watch, or Bluetooth tag that Latter tracks by Area. Latter displays are adopted under Discovered Devices.","dialogs.ble_discovered_label":"Discovered Bluetooth Devices","dialogs.ble_enter_manually":"Enter manually\u2026","dialogs.ble_name_label":"Name","dialogs.ble_name_placeholder":"e.g. phone, watch, keys","dialogs.ble_addr_label":"Target address or entity","dialogs.ble_addr_placeholder":"AA:BB:CC:DD:EE:FF, iBeacon UUID, or tracker entity","dialogs.ble_addr_help":"Enter a static BLE MAC address, iBeacon UUID (with optional major:minor), or Home Assistant Companion App or tracker entity.","dialogs.ble_person_label":"Assigned person (optional)","dialogs.save_group_title":"Save custom group","dialogs.save_group_body":"Saves this Device's settings as a reusable Device group and assigns this Device to it.","dialogs.save_group_name_placeholder":"e.g. Nightstands, Guest suites","dialogs.save_group_desc_placeholder":"Optional summary of these settings","confirm.blast_radius_one":"Affects 1 Device","confirm.blast_radius_many":"Affects {count} Devices","confirm.remove_device.title":"Remove {title}?","confirm.remove_device.body":'Removes "{title}" from Latter and deletes its stored Latter preferences and shortcuts. Your ESPHome device stays in Home Assistant.',"confirm.remove_ble_tag.body":'Removes "{title}" from Latter and stops tracking its Area presence.',"confirm.remove_device.confirm":"Remove Device","confirm.restart_device.title":"Restart {name}?","confirm.restart_device.body":"Reboots this Device now. Wi-Fi and Home Assistant reconnect automatically.","confirm.restart_device.confirm":"Restart Device","confirm.reset_device.title":"Reset to defaults?","confirm.reset_device.body":"Wi-Fi and pairing are kept, so the Device rejoins Home Assistant automatically. Its ESPHome binding and Music Assistant player link are kept too.","confirm.reset_ble_tag.body":"Resets this BLE tag's Area tracking settings to defaults while keeping its Bluetooth address.","confirm.reset_ble_tag.latter_desc":"Resets Area tracking, fallback Area, and override settings to defaults.","confirm.reset_device.device_settings":"Settings saved on the Device","confirm.reset_device.device_settings_desc":"Erases everything saved on the Device and restarts it.","confirm.reset_device.latter_options":"Latter settings for this Device","confirm.reset_device.latter_options_desc":"Resets shortcuts, group assignment, and Latter preferences for this Device to factory defaults.","confirm.reset_device.confirm":"Reset","confirm.restore_backup.title":"Restore from backup?","confirm.restore_backup.body":"Overwrites current Latter settings with the selected JSON backup file.","confirm.restore_backup.confirm":"Restore backup","confirm.delete_group.title":'Delete group "{name}"?',"confirm.delete_group.body":"Devices currently assigned to this group keep their settings and switch to Custom.","confirm.delete_group.confirm":"Delete group","confirm.reset_group.title":'Reset "{name}" to preset defaults?',"confirm.reset_group.body":"Restores the built-in power, wake, and scope defaults for this group and applies them to assigned Devices.","confirm.reset_group.confirm":"Reset preset","confirm.rotate_signing_key.title":"Rotate media link signing key?","confirm.rotate_signing_key.body":"Refreshes the private key securing camera, wallpaper, and doorbell audio links; connected Devices update automatically.","confirm.rotate_signing_key.confirm":"Rotate signing key","confirm.delete_photo.title":'Delete photo "{name}"?',"confirm.delete_photo.body":"Permanently deletes this photo from the System library and removes it from any Device wallpapers or Photo frames.","confirm.delete_photo.confirm":"Delete photo","confirm.delete_photos_bulk.title":"Delete {count} photos?","confirm.delete_photos_bulk.body":"Permanently deletes the selected photos and removes them from any Device wallpapers or Photo frames.","confirm.delete_photos_bulk.confirm":"Delete photos","confirm.delete_collection.title":'Delete collection "{name}"?',"confirm.delete_collection.body":"Deletes this collection label. Photos inside stay in your Photo library.","confirm.delete_collection.confirm":"Delete collection","confirm.delete_pinned_page.title":"Delete {page}?","confirm.delete_pinned_page.body_one":"Removes 1 tile on this page and shifts later pages up.","confirm.delete_pinned_page.body_many":"Removes {count} tiles on this page and shifts later pages up.","confirm.delete_pinned_page.confirm":"Delete page","confirm.copy_pinned.title":"Copy pinned layout from {device}?","confirm.copy_pinned.body_one":"Replaces this Device's 1 pinned tile and page titles with the layout from {device}.","confirm.copy_pinned.body_many":"Replaces this Device's {count} pinned tiles and page titles with the layout from {device}.","confirm.copy_pinned.confirm":"Copy layout","photos.subtitle":"Shared System photo library and collections used for Device wallpapers and Photo frame screensavers.","photos.upload_btn":"Upload photos","photos.import_media_btn":"Import from Media","photos.new_collection_btn":"New collection","photos.new_collection_placeholder":"Collection name (e.g. Family, Landscapes)\u2026","photos.create_collection":"Create","photos.rename_collection_aria":"Rename collection {name}","photos.delete_collection_aria":"Delete collection {name}","photos.rename_collection_placeholder":"Collection name\u2026","photos.filter_all":"All","photos.filter_defaults":"Built-in defaults","photos.filter_my_photos":"My photos","photos.filter_uncategorized":"Uncategorized","photos.search_placeholder":"Search photos by name\u2026","photos.search_aria":"Search photos","photos.select_mode_btn":"Select","photos.done_selecting_btn":"Done selecting","photos.selected_count_one":"1 selected","photos.selected_count_many":"{count} selected","photos.select_all_page":"Select page","photos.clear_selection":"Clear selection","photos.bulk_collection_aria":"Choose collection for selected photos","photos.bulk_choose_collection":"\u2014 Choose collection \u2014","photos.bulk_add_to_collection":"Add to collection","photos.bulk_remove_from_collection":"Remove from collection","photos.bulk_delete_btn":"Delete selected","photos.delete_defaults_hint":"Built-in default photos cannot be deleted.","photos.badge_dynamic":"Dynamic","photos.badge_default":"Default","photos.badge_media":"Media","photos.edit_photo_aria":"Edit photo {name}","photos.select_photo_aria":"Select photo {name}","photos.empty_library":"No photos match this filter. Upload photos or import from Home Assistant Media.","photos.page_status":"Showing {start}\u2013{end} of {total}","photos.prev_page":"Previous","photos.next_page":"Next","photos.created_collection_toast":'Created collection "{name}"',"photos.renamed_collection_toast":'Renamed collection to "{name}"',"photos.deleted_collection_toast":"Deleted collection","photos.updated_photo_toast":"Saved photo changes","photos.deleted_photo_toast":"Deleted photo","photos.bulk_updated_one_toast":"Updated 1 photo","photos.bulk_updated_many_toast":"Updated {count} photos","photos.bulk_deleted_one_toast":"Deleted 1 photo","photos.bulk_deleted_many_toast":"Deleted {count} photos","photo_edit.title":"Edit photo","photo_edit.vanished":"This photo was deleted in another session.","photo_edit.name_label":"Photo name","photo_edit.name_placeholder":"Enter a photo name\u2026","photo_edit.crop_hint":"Drag or use arrow keys to pan and use the slider to zoom. Originals are kept intact so every display shape stays sharp.","photo_edit.crop_canvas_aria":"Photo crop preview. Use arrow keys to pan, Shift with arrow keys for larger steps, or Home to center.","photo_edit.crop_centered":"Crop centered","photo_edit.crop_panned":"Crop position {x}%, {y}%","photo_edit.aspect_aria":"Preview display shape","photo_edit.aspect_square":"Square + circle","photo_edit.aspect_round":"Round","photo_edit.aspect_widescreen":"Widescreen","photo_edit.zoom_label":"Zoom","photo_edit.reset_crop":"Reset crop","photo_edit.collections_label":"Collections","photo_edit.collections_empty":"Create a collection in Photos to organize photos into albums.","photo_edit.dimensions_meta":"{width} \xD7 {height} px","photo_edit.source_media":"Imported from {path}","photo_upload.title":"Upload photos","photo_upload.dropzone_title":"Drag & drop photos here, or browse","photo_upload.dropzone_hint":`JPEG, PNG, or WebP up to ${Jt} MB each. Select multiple files at once.`,"photo_upload.choose_files":"Choose files","photo_upload.add_more":"Add more files","photo_upload.collection_label":"Add all to collection","photo_upload.no_collection":"\u2014 No collection \u2014","photo_upload.upload_all_one":"Upload photo","photo_upload.upload_all_many":"Upload all ({count})","photo_upload.uploading_progress":"Uploading {current} of {total} \u2014 {percent}%","photo_upload.remove_staged_aria":"Remove {name} from upload queue","photo_upload.select_staged_aria":"Adjust crop for {name}","photo_upload.uploaded_one_toast":"Uploaded 1 photo","photo_upload.uploaded_many_toast":"Uploaded {count} photos","photo_upload.file_too_large":`Skipped "{name}" (exceeds ${Jt} MB limit)`,"media_import.title":"Import from Home Assistant Media","media_import.subtitle":"Browse local Media folders and mounted NAS shares configured in Home Assistant.","media_import.root_label":"Media folder","media_import.up_folder":"Up","media_import.select_all_folder":"Select all in folder","media_import.clear_folder_selection":"Clear selection","media_import.already_imported":"Imported","media_import.too_large":`Over ${Jt} MB`,"media_import.empty_folder":"No subfolders or supported images found in this folder.","media_import.empty_roots":"No Home Assistant Media directories are configured. Add local folders or network storage under Settings \u2192 System \u2192 Storage in Home Assistant.","media_import.collection_label":"Add to collection","media_import.new_from_folder":"New collection from folder name","media_import.new_collection_name":"New collection name","media_import.import_btn_one":"Import 1 photo","media_import.import_btn_many":"Import {count} photos","media_import.importing_btn":"Importing\u2026","media_import.progress_batch":"Importing {done} of {total} photos\u2026","media_import.summary_toast_one":"Imported 1 photo{skippedSuffix}{failedSuffix}","media_import.summary_toast_many":"Imported {imported} photos{skippedSuffix}{failedSuffix}","media_import.skipped_suffix_one":" (1 duplicate skipped)","media_import.skipped_suffix_many":" ({count} duplicates skipped)","media_import.failed_suffix":" ({count} failed)","photo_picker.title_wallpaper":"Choose wallpaper","photo_picker.title_screensaver":"Choose Photo frame photos","photo_picker.mode_aria":"Photo selection mode","photo_picker.mode_photos":"Photos","photo_picker.mode_collection":"Collection","photo_picker.collection_label":"Photo collection","photo_picker.custom_hint":"Pick one photo for a static image, or multiple photos to rotate through.","photo_picker.single_hint":"Choose one photo to apply.","photo_picker.choose_photo_btn":"Choose photo\u2026","photo_picker.custom_selected_one":"1 photo selected","photo_picker.custom_selected_many":"{count} photos selected","photo_picker.apply_btn":"Apply selection","photo_picker.empty":"No photos available for this mode yet. Upload photos to get started.","photo_picker.no_search_matches":"No photos match your search.","groups.pool_off":"Off","groups.pool_all":"All photos","groups.pool_defaults":"Built-in defaults","groups.pool_uploads":"My photos","groups.pool_custom":"Custom selection","groups.pool_collection_prefix":"Collection: {name}","groups.pool_photo_prefix":"Photo: {name}","groups.screensaver_pool_label":"Photo frame source","groups.screensaver_camera_entity_label":"Screensaver camera","groups.screensaver_camera_grid_label":"Grid cameras","groups.wallpaper_pool_label":"Wallpaper source","confirm.reset_dock.title":"Reset App Dock to default?","confirm.reset_dock.body":"Restores the default native apps on the App Dock and removes custom dock shortcuts on this Device.","confirm.reset_dock.confirm":"Reset dock","confirm.clear_ble_signature.title":"Clear BLE signature for {area}?","confirm.clear_ble_signature.body":"Removes saved Bluetooth calibration for {area} and returns to standard signal-strength distance estimation.","confirm.clear_ble_signature.confirm":"Clear signature","confirm.clear_pin.title":"Clear security PIN?","confirm.clear_pin.body":"Removes the configured security PIN. Locks, garages, alarms, and on-device settings set to Require PIN stay blocked until a new PIN is set.","confirm.clear_device_pin.body":"Removes this Device's custom PIN override. This Device will fall back to the System security PIN.","confirm.clear_pin.confirm":"Clear PIN","confirm.apply_batch.title":"Apply staged changes to {count} Devices?","confirm.apply_batch.body_one":"Pushes 1 staged setting change to {count} target Devices.","confirm.apply_batch.body_many":"Pushes {settingCount} staged setting changes to {count} target Devices.","confirm.apply_batch.settings_list":"Settings: {settings}","confirm.apply_batch.confirm":"Apply changes","offline.device_banner_title":"Device is offline or hibernating","offline.device_banner_title_mains":"Device is offline","offline.device_sleeping_title":"Device is sleeping","offline.device_banner_body":"Settings saved here are queued in Home Assistant and sync automatically when this Device wakes or reconnects. Live quick actions are unavailable while offline.","offline.ble_tx_off_title":"BLE transmitter not active ({state})","offline.ble_tx_off_body":"Enable the BLE Transmitter sensor in the Home Assistant Companion App on this phone so Bluetooth proxies can detect its Area.","firmware.outdated_banner_detail":"This Device reports Protocol v1 rev {reported}, which is below the minimum required rev {required}. Update the Device firmware in ESPHome.","firmware.outdated_banner_min":"This Device is below the minimum required Protocol v1 revision ({required}). Update the Device firmware in ESPHome.","firmware.outdated_banner_body":"This Device is below the minimum required Protocol v1 revision. Update the Device firmware in ESPHome.","card.status":"Status","card.quick_actions":"Quick actions","card.assignments":"Assignments","card.nearby_proxies":"Nearby proxies","card.timers_alarms":"Timers & alarms","card.sensors_controls":"Sensors & controls","card.wallpapers":"Wallpapers","card.brightness":"Brightness","card.colors":"Colors","card.screensaver":"Screensaver","card.home_screen":"Home screen","card.app_dock":"App Dock","card.diagnostics":"Diagnostics","card.developer_telemetry":"Developer & telemetry","card.replace_hardware":"Replace hardware","card.replace_hardware_body":"Replaced this board or reflashed under a new ESPHome name? Use Reconfigure in Home Assistant Integrations to link the new hardware while keeping all shortcuts, Area rules, and settings.","card.danger_zone":"Danger zone","devices.col_device":"Device","devices.col_model":"Model","devices.col_area":"Area","devices.col_group":"Group","devices.col_status":"Status","devices.col_actions":"Open","devices.filter_aria":"Filter managed Devices by category","devices.all":"All Devices","devices.online":"Online Devices","devices.roaming":"Roaming Devices","devices.stationary":"Stationary Devices","devices.latter_displays":"Latter displays","devices.ble_tracked":"BLE-tracked Devices","devices.phones":"Phones","devices.ble_tags":"BLE tags","devices.group_phone":"Phone","devices.group_ble_tag":"BLE tag","devices.assigned_person":"Assigned to a person","devices.updates_available":"Updates available","devices.group_prefix":"Group: {name}","devices.empty_filtered":"No Devices match this category.","devices.empty_zero_title":"No managed Devices yet","devices.empty_zero_body":"Adopt discovered Latter displays, add Bluetooth tags for Area presence, or configure Area presence sensors.","devices.open_discovered":"View discovered Devices","devices.open_area_presence":"Configure Area presence","discovered.latter_devices":"Latter Devices","discovered.bluetooth_devices":"Bluetooth Devices","discovered.bt_subtitle":"Adopt phones, watches, or tags for Area presence (enable the Companion App BLE Transmitter on phones).","discovered.group_prefix":"Group: {name}","discovered.person_prefix":"Person: {name}","discovered.empty_latter":"No unconfigured Latter Devices found in Home Assistant. Newly added ESPHome Devices running Latter firmware appear here automatically.","discovered.web_installer":"Open web installer","discovered.getting_started":"Getting started guide","discovered.ignored_count":"Ignored ({count})","discovered.default_latter_title":"Latter Device","discovered.default_latter_model":"Latter ESPHome Device","discovered.default_ble_kind":"BLE Device","discovered.meta_node":"Node: {node}","discovered.meta_area":"Area: {area}","discovered.meta_nearest_area":"Nearest Area: {area}","discovered.group_select_aria":"Device group for {title}","discovered.auto_group_option":"Auto ({group})","discovered.auto_group_pending":"Auto-detect","discovered.person_select_aria":"Assigned person for {title}","discovered.adopt_aria":"Adopt {title}","discovered.ignore_aria":"Ignore {title}","discovered.restore_aria":"Restore {title}","discovered.search_ble_aria":"Search discovered Bluetooth Devices","discovered.search_ble_placeholder":"Search name, address, or Area\u2026","discovered.filter_ble_aria":"Filter discovered Bluetooth Devices","discovered.all_ble":"All Bluetooth Devices","discovered.phones_trackers":"Phones & trackers","discovered.named_ble":"Named BLE advertisements","discovered.sort_ble_aria":"Sort discovered Bluetooth Devices","discovered.sort_name":"Sort: Name (A\u2013Z)","discovered.sort_rssi":"Sort: Signal strength","discovered.sort_area":"Sort: Nearest Area","discovered.pause_list":"Pause list","discovered.resume_list":"Resume list","discovered.paused_hint":"List updates paused ({count} shown). Select Resume list to refresh.","discovered.empty_ble_filtered":"No Bluetooth Devices match this filter.","discovered.empty_ble_none":"No unadopted Bluetooth Devices nearby.","discovered.show_more":"Show more ({more})","discovered.show_fewer":"Show fewer","discovered.adopted_toast":'Adopted "{title}"',"discovered.ignored_toast":'Ignored "{title}"',"discovered.restored_toast":'Restored "{title}" to discovered list',"wp_gallery.builtin":"Built-in","wp_gallery.uploading":"Uploading\u2026","wp_gallery.upload_progress_aria":"Wallpaper upload progress","dev_common.managed_by_group":"Managed by {group}","dev_overview.waiting_for_reading":"Waiting for reading","dev_overview.tile_area":"Area","dev_overview.tile_current_area":"Current Area","dev_overview.tile_closest_proxy":"Closest proxy","dev_overview.ble_presence_meta":"BLE presence","dev_overview.tile_battery":"Battery","dev_overview.tile_power":"Power","dev_overview.tile_ble_signal":"BLE signal","dev_overview.tile_wifi_signal":"Wi-Fi signal","dev_overview.tile_ble_target":"BLE target","dev_overview.ble_address_meta":"Bluetooth address","dev_overview.tile_firmware":"Firmware","dev_overview.closest_badge":"Closest","dev_overview.no_nearby_proxies":"No BLE proxies are currently hearing this Device.","dev_overview.more_proxies_drawer":"More proxies ({count})","dev_overview.open_in_presence":"Open in Presence","dev_overview.qa_find_my":"Find my Device","dev_overview.qa_trigger_va":"Trigger voice assistant","dev_overview.qa_activate_screensaver":"Activate screensaver","dev_overview.qa_exit_screensaver":"Exit screensaver","dev_overview.qa_restart":"Restart Device","dev_overview.speaker_volume_desc":"Controls this Device's built-in speaker (voice replies and local playback).","dev_overview.speaker_volume_desc_remote":"Controls this Device's built-in speaker (voice replies and local playback). Music plays on {speaker}.","dev_overview.restart_device":"Restart Device","dev_overview.restart_device_desc":"Reboots this Device; Wi-Fi and active sessions reconnect automatically.","dev_overview.restart_btn":"Restart","dev_overview.empty_quick_actions":"No live actions reported by this Device.","dev_overview.device_group_label":"Device group","dev_overview.device_group_custom_desc":"Uses individual operational settings; save as a reusable group or pick an existing preset.","dev_overview.device_group_preset_desc":"Applies shared power, wake, and screensaver settings (plus Display or Interface if enabled).","dev_overview.device_category_label":"Device category","dev_overview.device_category_desc":"Classifies this Bluetooth Device under Phones or BLE tags across Managed Devices.","dev_overview.auto_category_option":"Auto ({category})","dev_overview.assigned_person_label":"Assigned person","dev_overview.assigned_person_desc":"Links this Device's Area presence to a Home Assistant person entity.","dev_overview.unassigned_option":"\u2014 Unassigned \u2014","dev_overview.remote_group_label":"Remote control scope","dev_overview.remote_group_desc":"Controls which TV and AV remotes appear in the Remote app.","dev_overview.remote_follow_area":"Follow Area","dev_overview.remote_all_system":"All System remotes","dev_overview.ringing_alert_text":"An alarm or timer is ringing on this Device.","dev_overview.dismissed_ringing_toast":"Dismissed ringing alert","dev_overview.active_timer_label":"Active timer","dev_overview.no_active_timer":"No active timer","dev_overview.running":"Running","dev_overview.paused":"Paused","dev_overview.cancel_timer":"Cancel timer","dev_overview.cancelled_timer_toast":"Cancelled timer","dev_overview.stopwatch_label":"Stopwatch","dev_overview.not_running":"Not running","dev_overview.reset_stopwatch":"Reset stopwatch","dev_overview.reset_stopwatch_toast":"Reset stopwatch","dev_overview.alarms_label":"Alarms","dev_overview.alarms_enabled_summary":"{count} enabled \u2022 {nextTime}","dev_overview.alarms_desc":`Syncs 2-way with on-device alarm edits (up to ${C.alarms_max} alarms, 1-minute precision).`,"dev_overview.alarms_group_aria":"Device alarms","dev_overview.add_alarm":"Add alarm","dev_overview.delete_alarm":"Delete alarm","dev_overview.no_alarms_configured":"No alarms configured.","dev_overview.alarm_time_label":"Alarm {index} time","dev_overview.alarm_schedule_label":"Alarm {index} schedule","dev_overview.alarm_rec_daily":"Daily","dev_overview.alarm_rec_weekdays":"Weekdays","dev_overview.alarm_rec_weekends":"Weekends","dev_overview.alarm_rec_once":"Once","dev_display.card_voice_assistant":"Voice assistant","dev_display.voice_visual_profile_desc":"Animation shown while the voice assistant listens and speaks.","dev_display.bedtime_brightness_override_note":"Bedtime mode is currently active and overriding screen brightness.","dev_display.bedtime_screensaver_override_note":"Bedtime mode is currently active and controlling automatic idle display. Preview still tests this screensaver.","dev_display.configure_bedtime_mode":"Configure bedtime mode","dev_display.configure_sleep_wake":"Sleep & wake","dev_display.ss_clock_show_weather_desc":"Show compact live temperature and condition on eligible clock faces. Also applies to the Clock face app.","dev_display.ss_clock_show_alarm_desc":"Show the next armed alarm time on eligible clock faces. Also applies to the Clock face app.","dev_display.bright_brightness_label":"Bright brightness","dev_display.dark_brightness_label":"Dark brightness","dev_display.ambient_live_status":"{area} \xB7 {lux} {unit} ({level}% ambient) \u2192 {screen}% screen","dev_display.ambient_live_status_sensor":"{area} \xB7 {lux} {unit} ({level}% ambient) \u2192 {screen}% screen \xB7 {sensor}","dev_display.auto_brightness_ambient_desc":"Scales smoothly between Dark brightness and Bright brightness using the active Area's light sensor (falls back to Sun synchronized without a sensor).","dev_display.auto_brightness_sun_desc":"Switches between Day brightness and Night brightness at sunrise and sunset.","dev_display.auto_brightness_schedule_desc":"Switches between Day brightness and Night brightness at your scheduled hours.","dev_display.auto_brightness_disabled_desc":"Keeps screen brightness at a fixed manual level.","dev_display.bright_brightness_area_desc":"Reached at or above {lux} {unit} (100% ambient) in {area}.","dev_display.dark_brightness_area_desc":"Held at or below {lux} {unit} (0% ambient) in {area}.","dev_display.bright_brightness_desc":"Screen brightness in a brightly lit Area (100% ambient, or daytime fallback).","dev_display.dark_brightness_desc":"Screen brightness in a dark Area (0% ambient, or nighttime fallback).","dev_display.configure_ambient_light":"Configure ambient light","dev_display.ambient_fallback_status":"No ambient light sensor in {area} \u2014 using Sun synchronized fallback.","dev_display.ambient_unassigned_status":"Locate or assign this Device to an Area to use ambient light.","dev_display.screensaver_preview_label":"Preview screensaver","dev_display.screensaver_exit_desc":"Wakes the display and exits the active screensaver immediately.","dev_display.preview_btn":"Preview","dev_display.exit_screensaver_btn":"Exit screensaver","dev_display.screensaver_photo_clock_desc":"Draws a compact subtle clock in the corner while displaying photos.","dev_display.screensaver_camera_clock_desc":"Draws a compact subtle clock in the corner while displaying live cameras.","dev_display.screensaver_camera_empty":"No cameras are configured for this Device. Screensaver falls back to Clock face until a camera is added.","dev_display.screensaver_camera_configure":"Configure cameras","dev_display.screensaver_camera_layout_grid":"2\xD72 grid","dev_display.screensaver_camera_layout_single":"Single camera","dev_display.screensaver_camera_single_label":"Camera","dev_display.screensaver_camera_single_desc":"Leave on Automatic to follow the pinned or first visible camera.","dev_display.screensaver_camera_single_auto":"Automatic (pinned or first)","dev_display.screensaver_camera_grid_label":"Grid cameras","dev_display.screensaver_camera_grid_auto":`Automatic (first ${C.screensaver_camera_grid_max} visible)`,"dev_display.screensaver_camera_grid_custom":`Custom (pick up to ${C.screensaver_camera_grid_max})`,"dev_display.screensaver_camera_slot_0":"Top-left","dev_display.screensaver_camera_slot_1":"Top-right","dev_display.screensaver_camera_slot_2":"Bottom-left","dev_display.screensaver_camera_slot_3":"Bottom-right","dev_display.screensaver_camera_slot_empty":"Empty","dev_display.screensaver_auto_brightness_label":"Automatic screensaver brightness","dev_display.screensaver_auto_brightness_desc":"Dims proportionally from current screen brightness while the screensaver is active. Turn off to set a fixed brightness level.","dev_display.wallpaper_scrim_desc":"Darkens the backdrop overlay over wallpapers to keep foreground text and controls readable.","dev_display.screensaver_pool_label":"Photo frame photos","dev_display.screensaver_pool_empty":"No photos selected \u2014 choose photos or a collection.","dev_display.screensaver_choose_photos":"Choose photos\u2026","dev_display.screensaver_shuffle_desc":"Randomizes photo order instead of advancing alphabetically.","dev_display.custom_color_label":"Custom color","dev_display.custom_color_desc":"Applies this color and sets Accent color to Custom.","dev_display.glass_style_desc":"Auto adapts contrast over bright backdrops, Clear keeps crisp translucent glass, and Dark uses high-contrast dark glass.","dev_display.current_color_option":"Current ({hex})","dev_display.add_color_btn":"Add color","dev_display.wallpapers_subtitle":"Shared photo library and collections cropped automatically for this display.","dev_display.choose_wallpaper":"Choose wallpaper\u2026","dev_display.manage_photo_library":"Manage photo library","dev_display.pool_single_meta":"Single photo \u2022 {name}","dev_display.pool_collection_meta":"Collection: {collection} ({count} photos)","dev_display.pool_collection_one_meta":"Collection: {collection} (1 photo)","dev_display.pool_custom_meta":"Custom selection ({count} photos)","dev_display.pool_custom_one_meta":"Custom selection (1 photo)","dev_display.pool_off_meta":"Off \u2014 no photos selected.","dev_display.wp_override_home_and_weather":"Live weather background is active on Home and Sky & weather \u2014 wallpapers appear on other screens.","dev_display.wp_override_home_only":"Weather background is enabled on Home \u2014 wallpapers appear across other screens.","dev_display.wp_override_weather_only":"Live weather background is active in Sky & weather \u2014 wallpapers appear on Home and other screens.","dev_display.open_interface":"Open Interface","dev_display.turn_off_wallpaper":"Turn off wallpaper","dev_display.rotation_interval_label":"Rotation interval","dev_display.rot_0":"Do not rotate","dev_display.rot_1":"Every minute","dev_display.rot_5":"Every 5 minutes","dev_display.rot_15":"Every 15 minutes","dev_display.rot_30":"Every 30 minutes","dev_display.rot_60":"Every hour","dev_display.rot_360":"Every 6 hours","dev_display.rot_1440":"Once a day","dev_display.cal_days":"{days} days","dev_interface.enable_home_desc":"Provides the Home screen and App Dock. Turn off to lock this Device to a single start screen app.","dev_interface.start_screen_multi_desc":"Choose the screen shown on startup. Swipe up from the bottom to return to Home.","dev_interface.start_screen_single_desc":"Single-app screen shown at all times while the Home screen is disabled.","dev_interface.time_format_desc":"Applies 12-hour or 24-hour time across Home, alarms, calendar, and schedules.","dev_interface.section_home_elements":"Home elements","dev_interface.section_home_background":"Background","dev_interface.home_clock_tap_desc":"Action when tapping the clock on Home.","dev_interface.clock_face_desc":"Visual style for the standalone clock face screen.","dev_interface.home_date_tap_desc":"Action when tapping the date on Home.","dev_interface.home_weather_tap_desc":"Action when tapping the weather on Home.","dev_interface.return_timeout_desc":"Resets idle screens back to Home unless media is playing or a live activity is active.","dev_interface.wake_greeting_desc":"Shows a brief morning, afternoon, or evening greeting after waking from standby.","dev_interface.weather_bg_desc":"Replaces the Home screen backdrop with a live sky matching current conditions.","dev_interface.sun_moon_label":"Sun & Moon","dev_interface.sun_moon_desc":"Choose which sky bodies appear on the live weather background.","dev_interface.activity_card_desc":"Shows live timers, alarms, media queue, stopwatch, and next calendar event on Home.","dev_interface.activity_sources_desc":"Choose and reorder which live items appear in the Activity card.","dev_interface.activity_src_calendar":"Calendar","dev_interface.activity_src_music_queue":"Music queue","dev_interface.activity_src_stopwatch":"Stopwatch","dev_interface.activity_src_alarms":"Alarms","dev_interface.activity_src_timers":"Timers","dev_interface.app_dock_desc":"Toggle, drag to reorder, and configure apps on the App Dock, or add custom subpage and Home Assistant entity shortcuts. Pinned hides automatically when empty.","dev_interface.active_dock_aria":"Active on App Dock","dev_interface.show_on_dock_aria":"Show {title} on App Dock","dev_interface.settings_title":"Settings","dev_interface.settings_locked_meta":"Always shown last on the App Dock","dev_interface.hidden_from_dock":"Hidden from dock","dev_interface.pinned_empty_meta":"Empty \u2014 auto-hidden on dock","dev_interface.pinned_count_meta":"{count} {shortcutWord} \u2022 {pages} {pageWord}","dev_interface.word_shortcut_one":"shortcut","dev_interface.word_shortcut_many":"shortcuts","dev_interface.word_page_one":"page","dev_interface.word_page_many":"pages","dev_interface.music_meta":"Art: {art} \u2022 Albums: {albums}","dev_interface.cameras_empty_meta":"No cameras configured","dev_interface.cameras_meta_one":"{view} \u2022 {framing} \u2022 1 camera","dev_interface.cameras_meta_many":"{view} \u2022 {framing} \u2022 {count} cameras","dev_interface.categories_enabled_one":"1 category enabled","dev_interface.categories_enabled_many":"{count} categories enabled","dev_interface.remote_follow_area":"Follow the active Area","dev_interface.remote_all":"All System remotes","dev_interface.weather_meta_live_sky":"Live weather sky","dev_interface.weather_meta_wallpaper":"Uses Device wallpaper","dev_interface.time_utc_world_one":"UTC + 1 world clock","dev_interface.time_utc_world_many":"UTC + {count} world clocks","dev_interface.time_world_one":"1 world clock","dev_interface.time_world_many":"{count} world clocks","dev_interface.time_local_utc":"Local time + UTC","dev_interface.time_local":"Local time","dev_interface.clock_24h":"24-hour","dev_interface.clock_12h":"12-hour","dev_interface.calendar_meta":"{tab} \u2022 {days}-day lookahead \u2022 Starts {weekday}","dev_interface.tools_enabled_one":"1 tool enabled","dev_interface.tools_enabled_many":"{count} tools enabled","dev_interface.games_enabled_one":"1 game enabled","dev_interface.games_enabled_many":"{count} games enabled","dev_interface.custom_route_meta":"Custom \u2022 {target}","dev_interface.custom_entity_confirm_meta":"Custom \u2022 {action} \u2022 Confirm \u2022 {target}","dev_interface.custom_entity_tap_meta":"Custom \u2022 {action} \u2022 1-tap \u2022 {target}","dev_audio.card_voice_wake":"Voice assistant & wake word","dev_audio.card_music_playback":"Music playback","dev_audio.card_device_sound":"Built-in speaker & alerts","dev_audio.wake_word_mode_desc":"When the microphone listens for wake words (Always on uses more battery).","dev_audio.wake_screen_on_assist_desc":"Turns the display on when a voice assistant session starts.","dev_audio.speaker_volume_desc":"Master volume for this Device's built-in speaker (voice replies and local playback).","dev_audio.alert_volume_desc":"Playback volume for alarms, timers, and notification chimes.","dev_audio.local_volume_step_desc":"Volume change per step when adjusting volume on this Device.","dev_audio.game_sfx_desc":"Plays sound effects during built-in on-device games.","dev_audio.vfm_desc":"Updates this roaming Device's Home Assistant Area when BLE presence settles in a new Area, so Area-less voice commands target where you are.","dev_audio.vfm_delay_label":"Voice Follows Me delay","dev_audio.vfm_delay_desc":`How long a BLE-detected Area stays stable before moving the Device (${T.area_follow_dwell_min_s} to ${T.area_follow_dwell_max_s} seconds).`,"dev_audio.ww_sensitivity_summary":"Wake word sensitivity (per model)","dev_audio.ww_active_chip":"Active","dev_audio.ww_sensitivity_hint":"Stricter presets reduce false wakes and automatically relax when Home Assistant's server-side wake word verification is active.","dev_audio.ww_cutoff_desc":`Detection threshold (${ma}\u2013${ha}; higher reduces false wakes).`,"dev_audio.default_speaker_label":"Default music speaker","dev_audio.default_speaker_desc":"Speaker the Music app controls on startup and wake. Alarms, timers, chimes, and Assist replies always use the built-in speaker.","dev_audio.default_speaker_area_auto":"\u2014 Active Area speaker (automatic) \u2014","dev_audio.ma_player_label":"Built-in speaker pairing","dev_audio.ma_player_unmatched_desc":"No Music Assistant player matched this Device's built-in speaker automatically. Choose its player for local library playback, queues, and lyrics.","dev_audio.ma_player_manual_desc":"Manual pairing override: {entity}. Select Automatic match to resume auto-detection.","dev_audio.ma_source_sendspin":"Sendspin","dev_audio.ma_source_device_registry":"Device registry","dev_audio.ma_source_mac":"MAC address","dev_audio.ma_source_model":"Hardware model","dev_audio.ma_source_direct":"Music Assistant","dev_audio.ma_source_manual":"Manual","dev_audio.ma_source_auto":"Automatic","dev_audio.ma_player_auto":"\u2014 Automatic match \u2014","dev_audio.area_handoff_desc":"Transfers active Music Assistant playback when this Device moves to or selects another Area.","dev_power.card_sleep_wake":"Sleep & wake","dev_power.idle_screen_timeout_label":"Idle screen timeout","dev_power.tap_to_wake_desc":"Wakes the screen when you tap the display.","dev_power.pickup_to_wake_desc":"Wakes the screen automatically when you pick up this Device.","dev_power.battery_screen_timeout_desc":"Turns off the screen on battery while staying connected to Wi-Fi.","dev_power.docked_idle_timeout_desc":"Idle time before the screensaver starts while plugged in.","dev_power.idle_screen_timeout_desc":"Idle time before the screensaver starts.","dev_power.battery_hibernate_timeout_desc":"Deep-sleeps on battery to save power; press the button to wake.","dev_power.card_power_battery":"Power & battery","dev_power.card_dnd_notifications":"Do not disturb & notifications","dev_power.card_dnd_notifications_subtitle":"Controls whether incoming alerts wake the screen or bypass Do not disturb.","dev_power.do_not_disturb_desc":"Silences chimes and popups; alarms and timers stay audible.","dev_power.card_bedtime":"Bedtime mode","dev_power.card_bedtime_subtitle":"Turns off or dims the display overnight, optionally mutes wake word, and silences non-critical chimes.","dev_power.bedtime_mode_desc":"Turns Bedtime mode on now until switched off or the schedule ends.","dev_power.bedtime_schedule_desc":"Turns Bedtime mode on and off automatically at scheduled hours.","dev_power.bedtime_idle_display_desc":"What the screen shows while idle during Bedtime mode.","dev_power.empty":"No sleep or bedtime settings reported by this Device.","dev_presence.card_area_tracking":"Area tracking","dev_presence.card_ble_identity":"BLE identity","dev_presence.open_area_presence":"Areas & presence","dev_presence.ble_beacon_mode_desc":"When this Device broadcasts its Bluetooth beacon for Area tracking (Always uses more battery).","dev_presence.track_ble_label":"Track Area with BLE proxies","dev_presence.track_ble_desc":"Uses Home Assistant Area-assigned Bluetooth proxies to locate this Device automatically. Turn off to pin it to one assigned Area.","dev_presence.auto_switch_desc":"Switches the Device's active Area controls automatically when BLE detects a move.","dev_presence.fallback_area_label":"Fallback Area","dev_presence.fallback_area_desc":"Default Home Assistant Area when no Bluetooth proxy is in range.","dev_presence.fallback_area_auto":"\u2014 Automatic (ESPHome Area) \u2014","dev_presence.assigned_area_label":"Assigned Area","dev_presence.assigned_area_desc":"Pins this Device's Area controls and Home Assistant Device Area to one location.","dev_presence.target_addr_label":"BLE target address or entity","dev_presence.target_addr_placeholder":"AA:BB:CC:DD:EE:FF or device_tracker.phone_ble","dev_presence.target_addr_help":"Leave blank on Latter displays to track their built-in BLE beacon MAC automatically.","dev_presence.target_addr_help_ble_tag":"Static Bluetooth MAC address, iBeacon UUID (with optional major:minor), or Home Assistant tracker entity.","dev_presence.ref_power_label":"Reference power (1 meter)","dev_presence.ref_power_placeholder_detected":"Auto ({dbm} dBm)","dev_presence.ref_power_help":`Leave blank to use auto-detected beacon power in dBm, or enter ${T.ble_ref_power_min_dbm} to ${T.ble_ref_power_max_dbm} dBm to calibrate this Device.`,"dev_presence.companion_low_title":"Companion App low-power beacon detected","dev_presence.companion_low_body":"Advertising at {txPower} power{modeSuffix}.{refSuffix} Set Transmit Power to Medium or High and Advertise Mode to Balanced in the Companion App for better multi-Area accuracy.","dev_presence.companion_mode_suffix":" ({mode} mode)","dev_presence.companion_ref_suffix":" Latter automatically compensates its 1 m reference power ({dbm} dBm).","dev_presence.companion_default_power":"default","dev_presence.ibeacon_uuid_label":"iBeacon UUID","dev_presence.ibeacon_uuid_placeholder":"Generated automatically per System","dev_presence.advanced_overrides":"Advanced BLE overrides","dev_presence.system_default_placeholder":"System default ({val})","dev_presence.override_attenuation_label":"Wall signal drop-off","dev_presence.override_attenuation_help":`Leave blank to inherit the System setting ({val}), or enter ${T.ble_attenuation_min} to ${T.ble_attenuation_max} (higher = stronger wall loss; default 2.2).`,"dev_presence.override_max_radius_label":"Maximum Area radius (m)","dev_presence.override_max_radius_ft_label":"Maximum Area radius (ft)","dev_presence.override_max_radius_help":"Leave blank to inherit the System setting ({val}), or enter a custom distance ceiling for this Device.","dev_presence.override_away_timeout_label":"Away timeout (seconds)","dev_presence.override_away_timeout_help":`Leave blank to inherit the System setting ({val} s), or enter ${T.ble_away_timeout_min_s} to ${T.ble_away_timeout_max_s} seconds for slow-advertising tags.`,"dev_tools.ble_signal":"BLE signal","dev_tools.ble_target":"BLE target","dev_tools.model":"Model","dev_tools.esphome_node":"ESPHome node","dev_tools.firmware_version":"Firmware version","dev_tools.firmware_core":"Firmware core","dev_tools.firmware_status":"Firmware status","dev_tools.wifi_signal":"Wi-Fi signal","dev_tools.battery":"Battery","dev_tools.ip_address":"IP address","dev_tools.mac_address":"MAC address","dev_tools.ma_builtin_link":"Built-in speaker Music Assistant link","dev_tools.ma_unmatched":"Unmatched","dev_tools.diagnostics_file_label":"Diagnostics file","dev_tools.diagnostics_file_desc":"Downloads redacted Home Assistant diagnostics for troubleshooting.","dev_tools.backup_row_label":"Device backup","dev_tools.backup_row_desc":"Downloads this Device's Latter configuration and settings as JSON.","dev_tools.perimeter_subtitle":"Protects unlocking doors, opening garages, disarming alarms, and on-device settings.","dev_tools.pin_policy_desc_prefix":"Auto requires a PIN on stationary wall panels when configured and allows roaming personal Devices. Effective policy:","dev_tools.security_pin_label":"Security PIN","dev_tools.security_pin_desc":`Optional ${C.pin_min_digits}-to-${C.pin_max_digits}-digit Device PIN override for locks, garages, alarms, and on-device settings. Never shown again after saving.`,"dev_tools.pin_placeholder_replace":"Enter new PIN to replace\u2026","dev_tools.pin_placeholder_new":`${C.pin_min_digits} to ${C.pin_max_digits} digits`,"dev_tools.save_pin":"Save PIN","dev_tools.clear_pin":"Clear PIN","dev_tools.manage_system_pin":"Manage System PIN","dev_tools.set_system_pin":"Set System PIN","dev_tools.reconfigure_in_ha":"Reconfigure in Home Assistant","dev_tools.reset_defaults_label":"Reset to defaults","dev_tools.reset_defaults_desc":"Resets on-device preferences and/or Latter settings while keeping Wi-Fi and Home Assistant pairing.","dev_tools.remove_device_label":"Remove Device","dev_tools.remove_device_desc":"Removes this Device from Latter. Your ESPHome device stays in Home Assistant.","dev_tools.remove_ble_tag_desc":"Removes this BLE tag from Latter and stops Area tracking.","dev_tools.telem_uptime":"Session uptime","dev_tools.profiler_label":"Telemetry profiler","dev_tools.profiler_desc":"Streams frame, power, and link diagnostics to ESPHome logs. Automatically turns off after 24 hours.","dev_tools.refresh_telemetry_label":"Runtime telemetry","dev_tools.refresh_telemetry_desc":"Requests an immediate RAM, PSRAM, and Wi-Fi link snapshot from this Device.","dev_tools.refresh_telemetry_toast":"Requested telemetry snapshot","dev_tools.telem_int_ram":"Internal RAM (free / min / largest)","dev_tools.telem_psram_min":"PSRAM low-water mark","dev_tools.telem_ble_beacon":"BLE beacon radio","dev_tools.telem_last_reset":"Last reset","dev_tools.telem_wifi_disc":"Wi-Fi disconnects","dev_tools.telem_beacon_timeouts":" ({count} beacon timeouts)","dev_tools.telem_wifi_avg_min":"Wi-Fi avg / min","dev_tools.telem_ha_sessions":"Home Assistant sessions","dev_tools.telem_max_gap":" (max gap {duration})","dev_tools.telem_nvs_writes":"NVS flash writes","dev_tools.telem_nvs_value":"{writes} writes ({erases} erases, {maxMs} ms max)","dev_system.settings_access_policy_desc":"Controls access to the on-device Settings menu. Quick actions always remain available.","dev_system.pin_required_warning":"No security PIN is set for this Device or System. Configure a PIN below so PIN-protected actions and settings can be unlocked.","common.noun_speaker":"speaker","common.noun_camera":"camera","common.noun_area_category":"Area category","common.noun_home_category":"Home category","common.noun_tool":"tool","common.noun_game":"game","common.noun_source":"source","common.noun_issue":"issue","shell.connect_failed":"Latter Studio could not connect.","shell.load_failed":"Latter Studio could not load.","confirm.action_failed":"Could not complete action","batch.apply_failed":"Could not apply staged batch settings","batch.choose_template_first":"Choose a template Device first","batch.copy_pushed":"Pushed list from template Device","batch.copy_failed":"Could not copy list across target Devices","presence_sys.missing_scanner_source":"Missing BLE scanner source","presence_sys.scanner_offset_failed":"Could not update BLE scanner offset","presence_sys.select_calibration_device_first":"Select a calibration Device first","presence_sys.signature_captured":"Captured Area signature","presence_sys.signature_capture_failed":"Signature capture failed","presence_sys.signature_cleared":"Cleared Area signature","presence_sys.signature_clear_failed":"Could not clear Area signature","presence_sys.area_fusion_failed":"Could not update Area presence settings","presence_sys.area_lux_failed":"Could not update Area ambient light","presence_sys.area_climate_failed":"Could not update Area climate sensors","presence_sys.calibrate_lux_failed":"Could not calibrate Area ambient light","dev_actions.unsupported_action":"Unsupported Device action: {action}","dev_actions.action_failed":"Device action failed","dev_actions.firmware_update_started":"Firmware update started","dev_interface.dock_restored":"Restored default App Dock","dev_interface.dock_max_shortcuts":"App Dock supports up to {max} shortcuts","cameras.preview_load_failed":"Could not load camera preview","tools.doorbell_add_camera_first":"Add a camera in Shared entities first","tools.doorbell_choose_device":"Choose a Device to test from","tools.doorbell_test_played":"Played test message on door speaker","tools.doorbell_test_failed":"Door speaker test failed","groups.enter_name_error":"Enter a Device group name","groups.created_toast":'Created group "{name}"',"groups.create_failed":"Could not create Device group","groups.choose_device_first":"Choose a Device first","groups.saved_from_device":"Saved from {device}","groups.saved_custom_toast":'Saved custom group "{name}"',"groups.save_custom_failed":"Could not save custom Device group","groups.deleted_toast":"Deleted Device group","groups.delete_failed":"Could not delete Device group","groups.reset_preset_failed":"Could not reset group preset","groups.update_baseline_failed":"Could not update group baseline","groups.update_scope_failed":"Could not update group scope","groups.choose_copy_source":"Choose a Device to copy settings from","groups.copied_to_baseline":"Copied Device settings into group baseline","groups.copy_to_baseline_failed":"Could not copy Device settings","lists.max_entries_reached":"Maximum of {cap} entries reached","photo_upload.upload_failed":"Photo upload failed","photos.update_photo_failed":"Could not update photo","photos.create_collection_failed":"Could not create collection","photos.rename_collection_failed":"Could not rename collection","photos.delete_collection_failed":"Could not delete collection","photos.delete_photo_failed":"Could not delete photo","photos.bulk_update_failed":"Could not update selected photos","photos.pool_update_failed":"Could not update photo selection","media_import.default_root":"Media","media_import.batch_limit_error":"At most {max} photos can be imported per batch","media_import.batch_limit_selected":"Selected the first {max} photos (batch limit)","media_import.browse_failed":"Could not browse Home Assistant Media","media_import.import_failed":"Media import failed","shortcuts.select_supported_icon":"Select a supported Material Design Icon","shortcuts.pick_matching_icon":"Click one of the matching icons below (or clear the icon search)","shortcuts.select_app_or_page":"Select an app or page to pin","shortcuts.select_target_page":"Select a target page","shortcuts.select_ha_entity":"Select a Home Assistant entity","shortcuts.unsupported_domain":"Unsupported entity domain '{domain}'","shortcuts.duplicate_error":"That shortcut is already in this list","security.pin_format_error":`Security PIN must be ${C.pin_min_digits} to ${C.pin_max_digits} digits`,"security.pin_saved":"Saved security PIN","security.pin_save_failed":"Could not save security PIN","security.pin_cleared":"Cleared security PIN","security.pin_clear_failed":"Could not clear security PIN","security.signing_key_rotated":"Rotated media link signing key","security.signing_key_rotate_failed":"Could not rotate signing key","support.diagnostics_unavailable":"Diagnostics entry ID is not available","support.diagnostics_failed":"Could not download diagnostics","support.system_diagnostics_failed":"Could not download System diagnostics","support.copy_summary_failed":"Could not copy version summary","color_wheel.invalid_hex":"Enter a valid 6-digit hex color","dev_system.removed_toast":"Removed Device from Latter","dev_system.remove_failed":"Could not remove Device","dev_system.reset_toast":"Reset Device to defaults","dev_system.reset_failed":"Could not reset Device","discovered.adopt_failed":"Could not adopt Latter Device","discovered.ignore_failed":"Could not ignore discovered Device","discovered.restore_failed":"Could not restore discovered Device","discovered.add_ble_failed":"Could not add BLE tag","discovered.add_ble_missing_fields":"Enter both a name and a Bluetooth address or entity","tools.checking_updates":"Checking firmware updates\u2026","tools.checked_devices_one":"1 checked Device","tools.checked_devices_many":"{count} checked Devices","tools.updates_available_one_toast":"1 firmware update available across {checkedDevices}","tools.updates_available_many_toast":"{available} firmware updates available across {checkedDevices}","tools.updates_up_to_date_one_toast":"Checked 1 Device \u2014 firmware is up to date","tools.updates_up_to_date_many_toast":"Checked {checked} Devices \u2014 all firmware is up to date","tools.updates_finished":"Firmware update check finished","tools.updates_failed":"Firmware update check failed","tools.enter_message_error":"Enter a message","tools.enter_title_error":"Enter a notification title","tools.notification_sent":"Screen notification sent","tools.broadcast_sent":"Voice broadcast sent","tools.announcement_failed":"Could not send message","tools.downloaded_system_backup":"Downloaded the System backup","tools.downloaded_device_backup":"Downloaded the Device backup","tools.backup_export_failed":"Backup export failed","tools.choose_backup_file":"Choose a JSON backup file first","tools.backup_invalid_json":"Could not read this backup file. Make sure you selected a valid Latter JSON backup.","tools.backup_invalid_scope":"This file does not appear to be a Latter System or Device backup.","tools.choose_restore_device":"Choose the Device to restore this Device backup onto","tools.restored_device_backup":"Restored the Device backup","tools.restored_system_backup":"Restored the System backup","tools.backup_restore_failed":"Backup restore failed","tools.logs_empty":"No events logged yet.","tools.logs_copied":"Copied logs to clipboard","tools.logs_copy_failed":"Could not copy logs","tools.logs_cleared":"Cleared internal logs","tools.logs_clear_failed":"Could not clear logs","ws.action_failed":"Action failed","ws.timeout":"Request timed out \u2014 check your Home Assistant connection and try again.","ws.connection_not_ready":"Home Assistant connection is not ready","ws.connection_unavailable":"Home Assistant WebSocket connection is unavailable","ws.unknown_system_command":"Unknown System command: {cmd}","ws.unknown_device_command":"Unknown Device command: {cmd}","ws.contract_command_missing":"Command {cmd} is not supported by this Studio revision","ws.choose_device_first":"Choose a Device first","ws.choose_device_export":"Choose a Device to export","ws.choose_device_restore":"Choose the Device to restore this backup onto","ws.sign_path_failed":"Could not sign Home Assistant path","ws.auth_not_ready":"Home Assistant authentication session is not ready","ws.access_token_unavailable":"Home Assistant access token is unavailable","ws.upload_choose_file":"Choose an image file first","ws.upload_too_large":`Photo must be ${Jt} MB or smaller`,"ws.upload_canceled":"Photo upload was canceled","ws.upload_network_error":"Network error while uploading photo","ws.upload_timed_out":"Photo upload timed out","ws.upload_http_error":"Photo upload failed (HTTP {status})","sc_domain.alarm_control_panel":"Security alarm","sc_domain.automation":"Automations","sc_domain.binary_sensor":"Binary sensors","sc_domain.button":"Buttons","sc_domain.climate":"Climate","sc_domain.counter":"Counters","sc_domain.cover":"Covers & blinds","sc_domain.device_tracker":"Device trackers","sc_domain.fan":"Fans","sc_domain.humidifier":"Humidifiers","sc_domain.input_boolean":"Input booleans","sc_domain.input_button":"Input buttons","sc_domain.input_number":"Input numbers","sc_domain.input_select":"Input selects","sc_domain.lawn_mower":"Lawn mowers","sc_domain.light":"Lights","sc_domain.lock":"Locks","sc_domain.media_player":"Media players","sc_domain.number":"Numbers","sc_domain.person":"People","sc_domain.scene":"Scenes","sc_domain.script":"Scripts","sc_domain.select":"Selects","sc_domain.sensor":"Sensors","sc_domain.siren":"Sirens","sc_domain.switch":"Switches","sc_domain.vacuum":"Vacuums","sc_domain.valve":"Valves","sc_domain.water_heater":"Water heaters","sc_domain.weather":"Weather","sc_action.none":"Display only","sc_action.inspect":"Open controls","sc_action.toggle":"Toggle","sc_action.turn_on":"Turn on","sc_action.turn_off":"Turn off","sc_action.open":"Open","sc_action.close":"Close","sc_action.stop":"Stop","sc_action.activate":"Activate","sc_action.run":"Run","sc_action.trigger":"Trigger","sc_action.toggle_enable":"Toggle enable","sc_action.enable":"Enable","sc_action.disable":"Disable","sc_action.press":"Press","sc_action.lock":"Lock","sc_action.unlock":"Unlock","sc_action.unlatch":"Unlatch","sc_action.disarm":"Disarm","sc_action.arm_home":"Arm home","sc_action.arm_away":"Arm away","sc_action.arm_night":"Arm night","sc_action.arm_vacation":"Arm vacation","sc_action.start":"Start","sc_action.pause":"Pause","sc_action.return_to_base":"Return to base","sc_action.spot_clean":"Spot clean","sc_action.locate":"Locate","sc_action.start_mowing":"Start mowing","sc_action.dock":"Dock","sc_action.play_pause":"Play / pause","sc_action.next_track":"Next track","sc_action.next_option":"Next option","sc_action.previous_option":"Previous option","dev_display.rot_custom_minutes":"Every {minutes} minutes","common.keep_one_tool_enabled":"Keep at least one tool enabled","common.keep_one_game_enabled":"Keep at least one game enabled","common.keep_one_category_enabled":"Keep at least one category enabled","shared.area_domain_scene":"Scene","shared.area_domain_light":"Light","shared.area_domain_cover":"Blind","shared.area_domain_fan":"Fan","shared.area_domain_switch":"Switch","shared.area_domain_climate":"Climate","shared.area_domain_media_player":"Speaker","shortcuts.max_dock_error":"App Dock supports up to {max} shortcuts","shortcuts.max_pinned_error":"Pinned app supports up to {max} shortcuts","protocol.requires_rev":"Requires firmware protocol v{rev}","protocol.requires_capability":"Requires firmware capability: {capability}","shell.site_selector":"Site","session.read_only_hint":"Read-only session \u2014 admin access required to make changes.","security.pin_policy_auto":"Auto (recommended)","security.pin_policy_allow":"Allow without PIN","security.pin_policy_require_pin":"Require PIN","security.pin_policy_block":"Block unlock & disarm"},ga={native_ble_tracking:"Track Area with BLE proxies",ble_auto_switch:"Auto-switch active Area",sync_device_area:"Voice Follows Me",area_follow_dwell_s:"Voice Follows Me delay",area_handoff:"Media Area handoff",security_pin_policy:"Entry & security policy",wallpaper_mode:"Wallpaper mode",wallpaper_source:"Wallpaper",wallpaper_collection:"Wallpaper collection",wallpaper_cycle_minutes:"Wallpaper rotation",screensaver_photo_mode:"Photo frame source",screensaver_photo_source:"Photo frame photo",screensaver_photo_collection:"Photo frame collection",screensaver_cycle_minutes:"Photo frame rotation",screensaver_shuffle:"Shuffle photos",device_custom_color:"Custom color",device_remote_group:"Remote control scope",activity_card:"Show Activity card",activity_sources:"Activity card sources",area_categories:"Area categories",home_categories:"Home categories",tools_items:"Enabled tools",games_items:"Enabled games",broadcast_speaker_entities:"Broadcast speakers",camera_visible_entities:"Visible cameras",camera_carousel_entities:"Carousel cameras",camera_pinned_entity:"Pinned camera",screensaver_camera_entity:"Screensaver camera",screensaver_camera_grid_entities:"Screensaver grid cameras"},_s={...Object.fromEntries(Bt.map(t=>[t.key,t.label])),...ga},fs={"Docked Only":"Docked only","Always On":"Always on",Disabled:"Disabled","Single Tap":"Single tap","Double Tap":"Double tap",Never:"Never","10s":"10 seconds","15s":"15 seconds","30s":"30 seconds","60s":"60 seconds","1 min":"1 minute","2 min":"2 minutes","5 min":"5 minutes","10 min":"10 minutes","15 min":"15 minutes","30 min":"30 minutes","Screen Off":"Screen off","Ambient Clock":"Ambient clock","Photo Frame":"Photo frame","Camera View":"Camera view",Aurora:"Aurora",Starfield:"Starfield","Digital Rain":"Digital rain",Fireworks:"Fireworks","Bioluminescent Reef":"Bioluminescent reef","Orbital Orrery":"Orbital orrery","Prism Silk":"Prism silk","Rain on Glass":"Rain on glass","Sun Synchronized":"Sun synchronized","Time Schedule":"Time schedule","Ambient Light":"Ambient light","Steel Blue":"Steel blue",Pink:"Pink",Blue:"Blue",Green:"Green",Custom:"Custom",Clear:"Clear",Dark:"Dark",Nebula:"Nebula",Solaris:"Solaris",Reticle:"Reticle",Filament:"Filament",Mirage:"Mirage",Ridge:"Ridge",Bloom:"Bloom","Rim Aura":"Rim aura",Jazzy:"Jazzy",Home:"Home",Pinned:"Pinned","Time App":"Time",Calendar:"Calendar","Clock Face":"Clock face",Media:"Music","Home Hub":"Home hub","Area Controls":"Area control",Remote:"Remote",Weather:"Sky & weather",Cameras:"Cameras",Games:"Games",Tools:"Tools","Match Clock Face":"Match clock face","Minimal Digital":"Minimal digital","Split-Flap":"Split-flap","Hybrid Ring":"Hybrid ring",Chronograph:"Chronograph","Poster Stack":"Poster stack","Nixie Tube":"Nixie tube","Word Clock":"Word clock","Live Weather":"Live weather","12-Hour (AM/PM)":"12-hour (AM/PM)","24-Hour":"24-hour","Day View":"Day view",Overview:"Overview","Current Weather":"Current weather","5-Day Forecast":"5-day forecast",Sunday:"Sunday",Monday:"Monday","Full Screen":"Full screen",Letterbox:"Letterbox",Standard:"Standard",None:"None","Art Only":"Art only","Art + Metadata":"Art + metadata","Always Visible":"Always visible","Now Playing":"Now playing",Lyrics:"Lyrics",Off:"Off",Alphabetical:"Alphabetical","Newest on Top":"Newest on top","Oldest on Top":"Oldest on top","Slightly sensitive":"Slightly sensitive","Moderately sensitive":"Moderately sensitive","Very sensitive":"Very sensitive","Handheld Only":"Handheld only","Handheld + Screen Off":"Handheld + screen off",Always:"Always","Live (Home Assistant)":"Live (Home Assistant)","Clear Night":"Clear night","Sunny / Clear Day":"Sunny / clear day","Partly Cloudy (Day)":"Partly cloudy (day)","Partly Cloudy (Night)":"Partly cloudy (night)","Cloudy / Overcast (Day)":"Cloudy / overcast (day)","Cloudy / Overcast (Night)":"Cloudy / overcast (night)","Fog / Mist (Day)":"Fog / mist (day)","Fog / Mist (Night)":"Fog / mist (night)","Rainy (Day)":"Rainy (day)","Rainy (Night)":"Rainy (night)","Pouring / Heavy Rain (Day)":"Pouring / heavy rain (day)","Pouring / Heavy Rain (Night)":"Pouring / heavy rain (night)","Snow (Day)":"Snow (day)","Snow (Night)":"Snow (night)","Thunderstorm (Day)":"Thunderstorm (day)","Thunderstorm (Night)":"Thunderstorm (night)","Windy (Day)":"Windy (day)","Windy (Night)":"Windy (night)",Grid:"Grid",Single:"Single",Carousel:"Carousel",Uncropped:"Uncropped",Fill:"Fill",Auto:"Auto","Low Bandwidth":"Low bandwidth",Snapshots:"Snapshots",Snapshot:"Snapshot","Live Video":"Live video",auto:"Auto (recommended)",allow:"Allow without PIN",require_pin:"Require PIN",block:"Block unlock & disarm",Open:"Open","Require PIN":"Require PIN","Studio Only":"Studio only","Warning & Critical":"Warning & critical","Critical Only":"Critical only",Light:"Light",Medium:"Medium",Day:"Day",Week:"Week",Month:"Month",Library:"Library",Queue:"Queue","3s":"3 seconds","6s":"6 seconds",Scrollable:"Scrollable bar","More Menu":"More button"};var vs={system_overview:"view.system_overview",shared_entities:"view.shared_entities",photos:"view.photos",remotes:"view.remotes",system_sync:"view.system_sync",area_tracking:"view.area_tracking",system_tools:"view.system_tools",select_device_prompt:"view.select_device_prompt",discovered_devices:"view.discovered_devices",dashboard:"view.dashboard",display:"view.display",interface:"view.interface",audio_voice:"view.audio_voice",power:"view.power",presence:"view.presence",system:"view.device_system"},_a=[7,14,30,60];var $d=[0,5,15,30,60,360,1440],Hd=[0,1,5,15,30,60,360,1440];function fa(t,e,o){let i=`dev_display.rot_${e}`;return i in Ee?t(i):o??t("dev_display.rot_custom_minutes",{minutes:e})}function qd(t){return _a.map(e=>({value:e,label:t("dev_display.cal_days",{days:e})}))}function Gd(t){return[{value:"auto",label:t("security.pin_policy_auto")},{value:"allow",label:t("security.pin_policy_allow")},{value:"require_pin",label:t("security.pin_policy_require_pin")},{value:"block",label:t("security.pin_policy_block")}]}function Vd(t,e){return e.map(o=>({value:o,label:fa(t,o)}))}var va=/\{([A-Za-z0-9_]+)\}/g;function ya(t,e){return e?t.replace(va,(o,i)=>{let s=e[i];return s==null?o:String(s)}):t}function R(t,e,o){let i=o&&o[t]||Ee[t]||t;return ya(i,e)}function ys(t,e,o){let i=String(t||"").trim();if(!i)return e||"\u2014";let s=o?.[`pref.${i}`];if(s)return s;let r=_s[i];if(r)return r;if(e&&e.trim())return e.trim();let n=i.replace(/_/g," ").trim();return n?n.charAt(0).toUpperCase()+n.slice(1):"\u2014"}function bs(t,e,o){let i=String(e??"");if(!i)return"";if(o){let s=t?o[`pref_option.${t}.${i}`]:void 0;if(s)return s;let r=o[`pref_option.${i}`];if(r)return r}return fs[i]??i}function ws(t,e,o,i){let s=String(e||"").trim(),r=t;if(s&&typeof r?.localize=="function"){let l=o?{...o}:void 0;for(let c of[".description",".title",""]){let u=`component.latter.issues.${s}${c}`;try{let d=r.localize(u,l);if(d&&d!==u&&!d.startsWith("component.latter."))return d}catch{}}}if(i)return i;if(!s)return R("issue.generic",{label:R("common.noun_issue")});let n=o?.detail!==void 0?String(o.detail):"";if(s==="missing_mapped_entity")return n?R("issue.missing_mapped_entity_detail",{detail:n}):R("issue.missing_mapped_entity");if(s==="device_crashed")return n==="stall"?R("issue.device_crashed_stall"):n?R("issue.device_crashed_detail",{detail:n}):R("issue.device_crashed");if(s==="outdated_firmware")return n?R("issue.outdated_firmware_detail",{detail:n}):R("issue.outdated_firmware");if(s==="integration_update_recommended")return n?R("issue.integration_update_recommended_detail",{detail:n}):R("issue.integration_update_recommended");let a=`issue.${s}`;return a in Ee?R(a,o):R("issue.generic",{label:s.replace(/_/g," ")})}function Kd(t,e,o){let i=String(e||"").trim(),s=i?t?.states?.[i]:void 0,r=t;if(s&&typeof r?.formatEntityState=="function")try{let a=r.formatEntityState(s,o);if(a)return a}catch{}return(o??s?.state??"")||"\u2014"}var ba=64,Ss=new Map,ks=new Map,xs=new Map,Cs=new Map,As=new Map,Ts=new Map,Ps=new Map,ri=typeof TextEncoder<"u"?new TextEncoder:null,wa=new Set(["minusSign","plusSign","integer","group","decimal","fraction"]);function Oe(t,e,o){if(!t.has(e)&&t.size>=ba){let i=t.keys().next().value;i!==void 0&&t.delete(i)}return t.set(e,o),o}function ae(t){return t?.locale}function le(t){let e=typeof navigator<"u"?navigator.language:"";return String(ae(t)?.language||t?.language||e||"en")}function Xd(t,e,o){let i=String(t??""),s=String(e??""),r=le(o),n=As.get(r);if(!n){try{n=new Intl.Collator(r,{numeric:!0,sensitivity:"base"})}catch{n=new Intl.Collator(void 0,{numeric:!0,sensitivity:"base"})}Oe(As,r,n)}return n.compare(i,s)}function di(t){switch(ae(t)?.number_format){case"comma_decimal":return{locale:"en-US",useGrouping:!0};case"decimal_comma":return{locale:"de-DE",useGrouping:!0};case"space_comma":return{locale:"fr-FR",useGrouping:!0};case"none":return{locale:le(t),useGrouping:!1};case"system":return{locale:void 0,useGrouping:void 0};default:return{locale:le(t),useGrouping:void 0}}}function _t(t,e){let o=`${t||"sys"}|${e.style||"decimal"}|${e.unit||""}|${e.minimumFractionDigits??""}|${e.maximumFractionDigits??""}|${String(e.useGrouping??"")}`,i=Ss.get(o);return i||Oe(Ss,o,new Intl.NumberFormat(t,e))}function Sa(t){let e=ks.get(t);return e||Oe(ks,t,new Intl.RelativeTimeFormat(t,{numeric:"auto"}))}function ka(t){switch(ae(t)?.date_format){case"DMY":return"en-GB";case"MDY":return"en-US";case"YMD":return"sv-SE";case"system":return;default:return le(t)}}function xa(t){let e=ae(t)?.time_format;if(e==="am_pm")return!0;if(e==="24")return!1}function Ms(t){let e=ae(t)?.time_format;if(e==="24")return"24-Hour";if(e==="am_pm")return"12-Hour (AM/PM)";let o=ae(t)?.language||t?.language||"",i=o||"sys",s=Ts.get(i);if(s)return s;let r="12-Hour (AM/PM)";try{new Intl.DateTimeFormat(o||void 0,{hour:"numeric"}).resolvedOptions().hour12===!1&&(r="24-Hour")}catch{}return Oe(Ts,i,r)}function Ds(t,e,o){let i=le(o),s=Cs.get(i);return s||(s=Oe(Cs,i,new Intl.DateTimeFormat(i,{hour:"numeric",minute:"2-digit",hour12:!0,timeZone:"UTC"}))),s.format(new Date(Date.UTC(2026,0,1,t,e,0)))}function Zd(t,e,o){let i=String(t??"").trim(),s=/^(\d{1,2}):(\d{2})$/.exec(i);if(!s)return i||"\u2014";let r=Number(s[1]),n=Number(s[2]);if(!Number.isFinite(r)||!Number.isFinite(n)||r<0||r>23||n<0||n>59)return i;let a=String(n).padStart(2,"0");if(e)return`${String(r).padStart(2,"0")}:${a}`;if(o)try{return Ds(r,n,o)}catch{}return`${r%12===0?12:r%12}:${a} ${r>=12?"PM":"AM"}`}function Qd(t,e,o){let i=Number(t);if(!Number.isFinite(i))return"\u2014";let s=(Math.round(i)%24+24)%24;if(e)return`${String(s).padStart(2,"0")}:00`;if(o)try{return Ds(s,0,o)}catch{}return`${s%12===0?12:s%12}:00 ${s>=12?"PM":"AM"}`}function ni(t,e,o="dt"){let i=`${o}|${t||"sys"}|${e.timeZone||"local"}|${String(e.hour12??"auto")}`,s=xs.get(i);return s||Oe(xs,i,new Intl.DateTimeFormat(t,e))}function Jd(t){let e=String(ae(t)?.first_weekday||"language").toLowerCase();if(e==="monday")return"Monday";if(e==="sunday")return"Sunday";let o=le(t),i=Ps.get(o);if(i)return i;let s="Sunday";try{let r=new Intl.Locale(o);(r.getWeekInfo?.()?.firstDay??r.weekInfo?.firstDay)===1&&(s="Monday")}catch{}return Oe(Ps,o,s)}function ai(t,e,o=1,i){if(t==null||t==="")return"\u2014";let s=Number(t);if(!Number.isFinite(s))return String(t);try{let{locale:r,useGrouping:n}=di(e);return _t(r,{...i!==void 0?{minimumFractionDigits:i}:{},maximumFractionDigits:o,useGrouping:n}).format(s)}catch{return String(s)}}function ec(t,e){if(t==null||t==="")return"\u2014";let o=Number(t);if(!Number.isFinite(o))return String(t);try{let{locale:i,useGrouping:s}=di(e);return _t(i,{style:"percent",maximumFractionDigits:0,useGrouping:s}).format(o/100)}catch{return`${Math.round(o)}%`}}function tc(t,e){if(t==null||!Number.isFinite(Number(t)))return"\u2014";let o=e?.config?.unit_system?.length,i=o==="mi"||o==="ft",s=i?Number(t)*3.28084:Number(t),r=i?"foot":"meter",n=i?"ft":"m",a=ae(e)?.number_format,{locale:l,useGrouping:c}=di(e);try{if(a==="comma_decimal"||a==="decimal_comma"||a==="space_comma"){let u=_t(l,{maximumFractionDigits:1,useGrouping:c}).format(s),d=_t(le(e),{style:"unit",unit:r,maximumFractionDigits:1}).formatToParts(s),m="",p=!1;for(let h of d)wa.has(h.type)?p||(m+=u,p=!0):m+=h.value;return p?m:`${u} ${n}`}return _t(l,{style:"unit",unit:r,maximumFractionDigits:1,useGrouping:c}).format(s)}catch{return`${s.toFixed(1)} ${n}`}}function oc(t,e){if(t==null||!Number.isFinite(Number(t)))return"\u2014";let o=Math.max(0,Math.round(Number(t)));try{let i=Sa(le(e));if(o<60)return i.format(-o,"second");let s=Math.round(o/60);if(s<60)return i.format(-s,"minute");let r=Math.round(o/3600);return r<24?i.format(-r,"hour"):i.format(-Math.round(o/86400),"day")}catch{return`${o}s ago`}}function Rs(t,e){if(t==null||t==="")return"";let o=typeof t=="number"?new Date(t<1e12?t*1e3:t):new Date(t);if(Number.isNaN(o.getTime()))return String(t);let i=ae(e),r=i?.time_zone==="server"&&!!e?.config?.time_zone&&e?.config?.time_zone?e.config.time_zone:void 0,n=xa(e);if(i?.date_format==="YMD")try{let l={year:"numeric",month:"2-digit",day:"2-digit",...r?{timeZone:r}:{}},c=ni("sv-SE",l,"ymd").formatToParts(o),u="",d="",m="";for(let g of c)g.type==="year"?u=g.value:g.type==="month"?d=g.value:g.type==="day"&&(m=g.value);let p={hour:"2-digit",minute:"2-digit",second:"2-digit",...n!==void 0?{hour12:n}:{},...r?{timeZone:r}:{}},h=ni(le(e),p,"time").format(o);return`${u}-${d}-${m} ${h}`}catch{return o.toISOString()}let a={year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"};n!==void 0&&(a.hour12=n),r&&(a.timeZone=r);try{return ni(ka(e),a,"dt").format(o)}catch{return o.toISOString()}}var Is={av:"AV",nvs:"NVS",tv:"TV",utc:"UTC",system:"System",site:"Site",sites:"Sites",area:"Area",areas:"Areas",device:"Device",devices:"Devices",role:"Role",roles:"Roles",policy:"Policy",policies:"Policies",bridge:"Bridge",bridges:"Bridges",latter:"Latter",repairs:"Repairs",bluetooth:"Bluetooth"},Ca=[[/\bhome assistant\b/gi,"Home Assistant"],[/\bmusic assistant\b/gi,"Music Assistant"],[/\bapp dock\b/gi,"App Dock"],[/\bvoice follows me\b/gi,"Voice Follows Me"],[/\bwi-fi\b/gi,"Wi-Fi"]];function Aa(t,e){if(!t)return t;let o=t.toLowerCase(),i=si[o]??Is[o];return i||(/^[a-z]+[A-Z]/.test(t)||/^[A-Z0-9]{2,}$/.test(t)?t:e?t.charAt(0).toUpperCase()+t.slice(1).toLowerCase():/^[A-Z][a-z]+$/.test(t)?t.toLowerCase():t)}function ic(t){let e=String(t||"").trim();if(!e)return"\u2014";let i=e.split(/\s+/).filter(Boolean).map((s,r)=>{let n=/^([([{"']*)(.*?)([)\]}"':,.?]*)$/.exec(s),a=n?.[1]??"",l=n?.[2]??s,c=n?.[3]??"";if(!l||a==="("&&c===")"&&/^(ms|s|m|h|d|dB|dBm|Hz|kHz|MHz|V|mV|A|mA|W|%|°C|°F)$/.test(l))return s;let u=l.toLowerCase(),d=si[u]??Is[u];if(d)return`${a}${d}${c}`;let m=l.split("-").map((p,h)=>Aa(p,r===0&&h===0)).join("-");return`${a}${m}${c}`}).join(" ");for(let[s,r]of Ca)i=i.replace(s,r);return i}function Ta(t,e){let o=String(e||"").trim(),i=String(t||"").trim();if(!i)return o;let s=i.replace(/\s*\(unavailable\)\s*$/i,"").trim();return o&&s.toLowerCase().endsWith(`(${o.toLowerCase()})`)?s=s.slice(0,s.length-(o.length+2)).trim():s=s.replace(/\s*\([a-z0-9_]+\.[a-z0-9_]+\)\s*$/i,"").trim(),s||o||i}function sc(t,e){let o=String(e||"").trim(),i=Ta(t,o);return i?i.toLowerCase()===o.toLowerCase()?o:i:o}function rc(t,e){let o=String(t.kind||"");return ws(e,o,t.detail?{detail:t.detail}:void 0)}function nc(t){if(t==null||!Number.isFinite(Number(t)))return 0;let e=Math.max(-95,Math.min(-35,Number(t)));return Math.round((e+95)/60*100)}function _e(t){let e=String(t||"").trim();if(e.length!==7||e.charCodeAt(0)!==35)return!1;for(let o=1;o<7;o+=1){let i=e.charCodeAt(o),s=i>=48&&i<=57,r=i>=65&&i<=70,n=i>=97&&i<=102;if(!s&&!r&&!n)return!1}return!0}function li(t){return Math.max(0,Math.min(255,Math.round(t))).toString(16).padStart(2,"0").toUpperCase()}function Es(t,e,o){return"#"+li(t)+li(e)+li(o)}function Pa(t,e,o){let i=o*e,s=i*(1-Math.abs(t/60%2-1)),r=o-i,n=0,a=0,l=0;return t<60?[n,a,l]=[i,s,0]:t<120?[n,a,l]=[s,i,0]:t<180?[n,a,l]=[0,i,s]:t<240?[n,a,l]=[0,s,i]:t<300?[n,a,l]=[s,0,i]:[n,a,l]=[i,0,s],[Math.round((n+r)*255),Math.round((a+r)*255),Math.round((l+r)*255)]}function ac(t,e,o){let[i,s,r]=Pa(t,e,o);return Es(i,s,r)}function Os(t){if(t&&typeof getComputedStyle=="function"){let e=getComputedStyle(t).getPropertyValue("--primary-color").trim();if(_e(e))return e.toUpperCase()}return Es(0,154,199)}function eo(){return!!(typeof globalThis.matchMedia=="function"&&globalThis.matchMedia("(prefers-reduced-motion: reduce)").matches)}async function ci(t,e){if(!t)return!1;try{if(typeof navigator<"u"&&typeof navigator.clipboard?.writeText=="function")return await navigator.clipboard.writeText(t),!0}catch{}if(typeof document>"u")return!1;try{let o=(e&&"querySelector"in e?e:null)??document.activeElement?.shadowRoot??document.querySelector("latter-studio")?.shadowRoot??null,i=o&&"activeElement"in o?o.activeElement:document.activeElement,r=o?.querySelector("dialog[open]")??null??document.body,n=document.createElement("textarea");n.className="offscreen",n.setAttribute("aria-hidden","true"),n.tabIndex=-1,n.readOnly=!0,n.value=t,r.appendChild(n),n.focus({preventScroll:!0}),n.select(),n.setSelectionRange?.(0,t.length);let a=typeof document.execCommand=="function"&&document.execCommand("copy");return r.removeChild(n),i?.focus?.({preventScroll:!0}),!!a}catch{return!1}}function ft(t,e){let o=new Blob([JSON.stringify(e,null,2)],{type:"application/json"}),i=URL.createObjectURL(o),s=document.createElement("a");s.href=i,s.download=t,document.body.appendChild(s),s.click(),document.body.removeChild(s),setTimeout(()=>URL.revokeObjectURL(i),1e3)}function fe(t,e=!1){t&&(e?globalThis.history.replaceState(null,"",t):globalThis.history.pushState(null,"",t),globalThis.dispatchEvent(new CustomEvent("location-changed",{bubbles:!0,composed:!0,detail:{replace:e}})))}function Ma(t,e){let o=String(t??"");if(e<=0||!o)return"";if(!ri)return o.slice(0,e);if(ri.encode(o).length<=e)return o;let i="";for(let s of o){if(ri.encode(i+s).length>e)break;i+=s}return i}function lc(t){let e=Number.isFinite(t)?Math.max(ii,Math.min(hs,Math.round(t))):ii;return`${e} (${(e/255).toFixed(3)})`}function dc(t,e,o){let i=Qt[t];if(!i)return o;let r=i.presets[e];return r===void 0?o:`${o} (${(r/255).toFixed(3)} \xB7 ${r})`}function to(t,e){let o=e.trimEdges??!0,i=e.disallowSemicolon??!1,s=String(t??""),r="",n=o;for(let c of s){let u=c.charCodeAt(0);if(u<32||u===127||c==="|"||i&&c===";"||c===""||c===""||c===" "||c==="	"||c==="\r"||c===`
`){n||(r+=" ",n=!0);continue}r+=c,n=!1}let a=o?r.trim():r,l=e.byteLimit?Ma(a,e.maxLength):a.length>e.maxLength?a.slice(0,e.maxLength):a;return o?l.trimEnd():l}function cc(t,e){return t==null?e:typeof t=="string"?!["","0","false","off","disabled"].includes(t.trim().toLowerCase()):!!t}function uc(t){let e=Number(t);return Number.isFinite(e)?e<=10?7:e<=21?14:e<=45?30:60:30}function pc(t,e){let o=Number.isFinite(t)?Math.max(0,t):.5,i=Number.isFinite(e)?Math.max(o+1,e):Math.max(o+1,40),s=Math.max(1,i-o);return o+Math.sqrt(1+s)-1}function mc(t,e){if(!Number.isFinite(t)||t<.05)return ai(0,e,0);let o=Math.min(1e5,t);return o<10?ai(o,e,1):ai(Math.round(o),e,0)}function hc(t,e,o){let i=Number.isFinite(e)?e:20,s=Number.isFinite(o)?o:80,r=Math.max(1,Math.min(100,Math.round(Math.min(i,s)))),n=Math.max(1,Math.min(100,Math.round(Math.max(i,s)))),a=Number.isFinite(t)?Math.max(0,Math.min(100,Math.round(t))):0;return Math.max(1,Math.min(100,r+Math.floor((a*(n-r)+50)/100)))}var fc=B`
  :host {
    display: block;
    box-sizing: border-box;
    min-inline-size: 0;
  }
  :host([hidden]) {
    display: none;
  }
  * {
    box-sizing: border-box;
  }
  .hidden {
    display: none !important;
  }
  h1,
  h2,
  h3,
  h4,
  p {
    margin: 0;
  }
  code,
  .mono {
    font-family: var(--studio-font-code);
    font-size: var(--studio-font-secondary);
  }
  a {
    color: var(--studio-btn-tonal-text);
  }
  dialog:modal,
  dialog::backdrop {
    overscroll-behavior: contain;
  }
`;var Ls=B`
  .card {
    min-inline-size: 0;
    container-type: inline-size;
    background: var(--studio-surface);
    border: var(--studio-card-border-width) solid var(--studio-card-border);
    border-radius: var(--studio-radius-card);
    box-shadow: var(--studio-card-shadow);
    color: var(--studio-text);
    scroll-margin-block-start: calc(var(--studio-header-height) + var(--studio-space-4));
    transition: border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease;
  }
  .card.danger { border-color: var(--studio-error); }
  .card.handoff-active {
    border-color: var(--studio-primary);
    box-shadow: var(--studio-card-handoff-shadow);
    background: var(--studio-handoff-surface);
  }
  .handoff-active[tabindex="-1"]:focus-visible { outline: none; }
  .card-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-3);
    padding-block: var(--studio-space-card-top) 0;
    padding-inline: var(--studio-space-4);
  }
  .card-heading {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    min-inline-size: 0;
    flex: 1 1 240px;
  }
  .card-title {
    font-size:var(--studio-font-card-title);
    font-weight: var(--studio-weight-regular);
    letter-spacing: var(--studio-card-title-tracking);
    line-height: var(--studio-line-height-condensed);
    text-wrap: balance;
  }
  .card-subtitle, .row-description, .help-text {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
  }
  .group-managed-hint {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
    inline-size: fit-content;
    max-inline-size: 100%;
    min-block-size: var(--studio-chip-min-height);
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height-condensed);
    text-decoration: none;
  }
  .card-header-actions {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .card-content {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-3);
    padding: var(--studio-space-4);
  }
  .card-actions {
    display: flex;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    padding: var(--studio-space-2);
    border-block-start: 1px solid var(--studio-divider);
  }
  details.card > summary {
    list-style: none;
    cursor: pointer;
    padding-block-end: var(--studio-space-card-top);
  }
  details.card > summary::-webkit-details-marker { display: none; }
  details.card > summary::after {
    content: "▾";
    content: "▾" / "";
    color: var(--studio-text-secondary);
  }
  @media (prefers-reduced-motion: no-preference) {
    details.card > summary::after {
      transition: transform 0.15s ease;
    }
  }
  details.card[open] > summary::after { transform: rotate(180deg); }
  details.card[open] > summary { border-block-end: 1px solid var(--studio-divider); }
  details.sub-collapsible {
    border-block-start: 1px solid var(--studio-divider);
    padding-block-start: var(--studio-space-3);
  }
  details.sub-collapsible > summary {
    cursor: pointer;
    font-weight: var(--studio-weight-medium);
  }
  details.sub-collapsible > .card-content {
    padding-block: var(--studio-space-3) 0;
    padding-inline: 0;
  }
  details.sub-collapsible.summary-row > summary {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-2);
    list-style: none;
  }
  details.sub-collapsible.summary-row > summary::-webkit-details-marker { display: none; }
  .summary-row-end {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-2);
  }
  .summary-chevron {
    color: var(--studio-text-secondary);
  }
  @media (prefers-reduced-motion: no-preference) {
    .summary-chevron {
      transition: transform 0.15s ease;
    }
  }
  details.sub-collapsible.summary-row[open] > summary .summary-chevron {
    transform: rotate(180deg);
  }
  .hub-domain-box {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
  }
  .hub-domain-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    min-block-size: var(--studio-control-height-compact);
  }
  .hub-domain-title {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    font-weight: var(--studio-weight-medium);
  }
  .hub-domain-title svg {
    inline-size: var(--studio-icon-size-lg);
    block-size: var(--studio-icon-size-lg);
    fill: var(--studio-primary-text);
    flex-shrink: 0;
  }
  .hub-domain-empty {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
    font-weight: var(--studio-weight-regular);
  }
  .hub-slot-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    padding-block-start: var(--studio-space-2);
    border-block-start: 1px solid var(--studio-divider);
  }
  .hub-slot-row > select {
    flex: 1 1 200px;
    min-inline-size: 0;
    max-inline-size: 100%;
  }
  .hub-slot-meta {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-1);
  }
  .area-presence-box {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-3);
    padding-inline: var(--studio-space-4);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    scroll-margin-block-start: calc(var(--studio-header-height) + var(--studio-space-4));
    transition: border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease;
  }
  .area-presence-box.handoff-active {
    border-color: var(--studio-primary);
    box-shadow: var(--studio-handoff-ring);
    background: var(--studio-primary-tint);
  }
  .area-box-head {
    display: flex;
    align-items: center;
    align-items: safe center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .area-box-heading {
    display: flex;
    align-items: center;
    align-items: safe center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .area-box-title {
    flex: 1 1 140px;
    min-inline-size: 0;
    font-size:var(--studio-font-section);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height-condensed);
  }
  .area-box-actions {
    display: flex;
    align-items: center;
    align-items: safe center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    margin-inline-start: auto;
  }
  .area-box-badges {
    display: flex;
    align-items: center;
    align-items: safe center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .area-box-meta {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
  }
  .area-presence-box > .settings-row {
    min-block-size: var(--studio-control-height);
    padding-block: var(--studio-space-2) 0;
    padding-inline: 0;
    border-block-start: 1px solid var(--studio-divider);
  }
  .area-presence-box > details.sub-collapsible {
    padding-block-start: var(--studio-space-2);
  }
  .area-presence-box > details.sub-collapsible > summary {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
  }
  .area-presence-box > details.sub-collapsible[open] > summary,
  .area-presence-box > details.sub-collapsible > summary:hover {
    color: var(--studio-text);
  }
  .subsection-title {
    padding-block-start: var(--studio-space-3);
    border-block-start: 1px solid var(--studio-divider);
    font-size:var(--studio-font-body);
    font-weight: var(--studio-weight-medium);
  }
  .card-content > .subsection-title:first-child,
  .card-content > .settings-list:first-child > .subsection-title:first-child,
  #system-controls-list > .settings-list:first-child > .subsection-title:first-child { padding-block-start: 0; border-block-start: none; }
  .lux-bounds-row {
    display: flex;
    align-items: center;
    align-items: safe center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .lux-bound-field {
    display: inline-flex;
    align-items: center;
    align-items: safe center;
    gap: var(--studio-space-1);
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
  }
  .lux-number-input {
    inline-size: var(--studio-lux-input-width);
    min-block-size: var(--studio-control-height-compact);
    padding-block: var(--studio-space-1);
    padding-inline: var(--studio-space-2);
  }
`;var Bs=B`
  .settings-list {
    display: flex;
    flex-direction: column;
  }
  .settings-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: var(--studio-space-4);
    min-block-size: var(--studio-row-min-height);
    padding-block: var(--studio-space-2);
    padding-inline: 0;
  }
  .settings-row-text {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
  }
  .row-label { font-weight: var(--studio-weight-regular); }
  .row-label-inline {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .row-description { line-height: var(--studio-line-height); text-wrap: pretty; }
  .settings-row-control {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .settings-row-control select,
  .settings-row-control .combobox,
  .settings-row-control input[type="text"],
  .settings-row-control input[type="search"],
  .settings-row-control input[type="number"],
  .settings-row-control input[type="time"],
  .settings-row-control input[type="password"] {
    inline-size: var(--studio-field-width);
    max-inline-size: 100%;
  }
  .settings-row-control input[type="number"],
  .settings-row-control input[type="time"],
  .settings-row-control input[type="password"] { inline-size: var(--studio-field-width-compact); }
  .settings-row.stacked { grid-template-columns: minmax(0, 1fr); }
  .settings-row.stacked .settings-row-control { justify-content: stretch; }
  .settings-row.stacked .settings-row-control > * { flex: 1 1 200px; inline-size: auto; }

  select,
  input[type="text"],
  input[type="search"],
  input[type="number"],
  input[type="time"],
  input[type="password"],
  textarea {
    min-block-size: var(--studio-control-height);
    padding-block: 0;
    padding-inline: var(--studio-space-3);
    border: none;
    border-block-end: 1px solid var(--studio-field-line);
    border-radius: var(--studio-radius-field) var(--studio-radius-field) 0 0;
    background: var(--studio-field-bg);
    color: var(--studio-text);
    color-scheme: inherit;
    font: inherit;
    transition: background-color 0.15s ease-out;
  }
  textarea {
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    resize: vertical;
  }
  select:hover,
  input[type="text"]:hover,
  input[type="search"]:hover,
  input[type="number"]:hover,
  input[type="time"]:hover,
  input[type="password"]:hover,
  textarea:hover {
    background: var(--studio-field-bg-hover);
  }
  select option, select optgroup {
    background-color: var(--studio-popup-bg);
    color: var(--studio-text);
  }
  input::placeholder, textarea::placeholder {
    color: var(--studio-text-secondary);
    opacity: 1;
  }
  input[readonly] { color: var(--studio-text-secondary); }
  input:user-invalid,
  select[aria-invalid="true"],
  input[aria-invalid="true"],
  textarea[aria-invalid="true"] {
    border-block-end-color: var(--studio-error-text);
  }
  .field-error-text {
    color: var(--studio-error-text);
    font-size:var(--studio-font-secondary);
    line-height: var(--studio-line-height-condensed);
  }
  input[type="file"] { color: var(--studio-text-secondary); font: inherit; }
  input[type="range"] { inline-size: var(--studio-range-width); accent-color: var(--studio-primary); }
  input[type="color"] {
    inline-size: var(--studio-control-height);
    block-size: var(--studio-control-height);
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
    padding: var(--studio-space-1);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-field-bg);
    color-scheme: inherit;
    cursor: pointer;
    flex-shrink: 0;
  }
  input[type="color"]:hover {
    border-color: var(--studio-field-line);
    background: var(--studio-field-bg-hover);
  }
  input[type="color"]:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
    border-color: var(--studio-primary-text);
  }
  input[type="color"]:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  input[type="color"]::-webkit-color-swatch-wrapper {
    padding: 0;
  }
  input[type="color"]::-webkit-color-swatch,
  input[type="color"]::-moz-color-swatch {
    border: none;
    border-radius: var(--studio-radius-field);
  }
  .color-inline-group {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .settings-row-control .color-inline-group input[type="text"],
  .color-inline-group input[type="text"] {
    inline-size: var(--studio-color-hex-width);
    max-inline-size: 100%;
    font-family: var(--studio-font-code);
    text-align: center;
  }

  select:focus-visible,
  input:focus-visible,
  textarea:focus-visible,
  button:focus-visible,
  a:focus-visible,
  summary:focus-visible,
  [tabindex]:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }
  select:focus-visible,
  input[type="text"]:focus-visible,
  input[type="search"]:focus-visible,
  input[type="number"]:focus-visible,
  input[type="time"]:focus-visible,
  input[type="password"]:focus-visible,
  textarea:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset-tight);
    border-block-end-color: var(--studio-primary-text);
    box-shadow: var(--studio-focus-underline-shadow);
  }
  select[aria-invalid="true"]:focus-visible,
  input[aria-invalid="true"]:focus-visible,
  textarea[aria-invalid="true"]:focus-visible {
    border-block-end-color: var(--studio-error-text);
    box-shadow: var(--studio-error-underline-shadow);
  }

  /* RTL-safe toggle switch */
  .switch {
    appearance: none;
    position: relative;
    inline-size: 48px;
    block-size: 24px;
    margin: 0;
    border: 1px solid var(--studio-switch-border);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-switch-track);
    cursor: pointer;
    flex-shrink: 0;
    transition: background-color 0.15s ease, border-color 0.15s ease;
  }
  .switch::after {
    content: "";
    position: absolute;
    inset-block-start: 2px;
    inset-inline-start: 2px;
    inline-size: 18px;
    block-size: 18px;
    border-radius: 50%;
    background: var(--studio-switch-thumb);
    box-shadow: var(--studio-switch-thumb-shadow);
    transition: background-color 0.15s ease;
  }
  @media (prefers-reduced-motion: no-preference) {
    .switch::after {
      transition: transform 0.15s ease, background-color 0.15s ease;
    }
  }
  .switch:checked {
    background: var(--studio-switch-on-track);
    border-color: var(--studio-switch-on-border);
  }
  .switch:checked::after {
    transform: translateX(24px);
    background: var(--studio-switch-on-thumb);
  }
  :host(:dir(rtl)) .switch:checked::after {
    transform: translateX(-24px);
  }
  .switch:disabled { opacity: 0.3; cursor: not-allowed; }

  .input-action-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .input-action-row > input:not([type="file"]),
  .input-action-row > select,
  .input-action-row > .combobox {
    flex: 1 1 180px;
    min-inline-size: 0;
  }
  .input-action-row > input[type="file"] { flex: 0 1 auto; max-inline-size: 100%; }

  .segmented {
    display: inline-flex;
    gap: var(--studio-space-1);
    padding: var(--studio-space-1);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-pill);
  }
  .segmented button {
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-3);
    border: none;
    border-radius: var(--studio-radius-pill);
    background: transparent;
    color: var(--studio-text-secondary);
    font: inherit;
    cursor: pointer;
  }
  .segmented button[aria-checked="true"] {
    background: var(--studio-btn-tonal-bg);
    color: var(--studio-btn-tonal-text);
  }
  .inline-switch {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-2);
    cursor: pointer;
    white-space: nowrap;
  }
  .list-row {
    display: flex;
    align-items: flex-end;
    gap: var(--studio-space-2);
    padding: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
  }
  .list-row-main {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: var(--studio-space-2);
    flex: 1;
    min-inline-size: 0;
  }
  .list-row-grow { flex: 1; min-inline-size: 0; }
  .list-block {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-3);
    padding: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
  }
  .list-row-head {
    display: flex;
    align-items: flex-end;
    gap: var(--studio-space-2);
  }
  .stacked-field {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
  }
  .stacked-field > label, .stacked-field > .field-label {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
  }
  .stacked-field > select,
  .stacked-field > input,
  .stacked-field > .combobox { inline-size: 100%; }
  .stack {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
  }

  /* Buttons */
  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: var(--studio-space-1);
    min-block-size: var(--studio-control-height);
    padding-block: 0;
    padding-inline: var(--studio-space-4);
    border: none;
    border-radius: var(--studio-radius-button);
    font: inherit;
    font-weight: var(--studio-weight-medium);
    line-height: 1;
    text-decoration: none;
    white-space: nowrap;
    cursor: pointer;
    transition: background-color 0.15s ease-out;
  }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .btn-compact {
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-3);
  }
  .btn-primary { background: var(--studio-btn-accent-bg); color: var(--studio-btn-accent-text); }
  .btn-primary:hover:not(:disabled) { background: var(--studio-btn-accent-bg-hover); }
  .btn-secondary { background: var(--studio-btn-tonal-bg); color: var(--studio-btn-tonal-text); }
  .btn-secondary:hover:not(:disabled) { background: var(--studio-btn-tonal-bg-hover); }
  .btn-text {
    background: transparent;
    color: var(--studio-btn-tonal-text);
    padding-block: 0;
    padding-inline: var(--studio-space-3);
  }
  .btn-text:hover:not(:disabled) { background: var(--studio-btn-plain-hover); }
  .btn-danger { background: var(--studio-danger-tonal-bg); color: var(--studio-danger-tonal-text); }
  .btn-danger:hover:not(:disabled) { background: var(--studio-danger-tonal-bg-hover); }
  .btn-danger-filled { background: var(--studio-danger-loud-bg); color: var(--studio-danger-loud-text); }
  .btn-danger-filled:hover:not(:disabled) { background: var(--studio-danger-loud-bg-hover); }
  .btn-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    inline-size: var(--studio-control-height);
    block-size: var(--studio-control-height);
    padding: 0;
    border: none;
    border-radius: 50%;
    background: transparent;
    color: inherit;
    font: inherit;
    cursor: pointer;
  }
  .btn-icon:disabled { opacity: 0.4; cursor: not-allowed; }
  .btn-icon:hover:not(:disabled) { background: var(--studio-hover); }
  .btn-icon.danger { color: var(--studio-error-text); }
  .btn-icon svg { inline-size: var(--studio-icon-size-xl); block-size: var(--studio-icon-size-xl); fill: currentColor; }
  .external-link-icon {
    inline-size: var(--studio-icon-size-sm);
    block-size: var(--studio-icon-size-sm);
    fill: currentColor;
    flex-shrink: 0;
  }
  .pin-toggle-btn {
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
  }

  .quick-action-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--studio-space-2);
    padding-block-end: var(--studio-space-3);
    border-block-end: 1px solid var(--studio-divider);
  }
  .quick-action-grid:last-child {
    padding-block-end: 0;
    border-block-end: none;
  }
  .quick-action-btn {
    justify-content: flex-start;
    gap: var(--studio-space-2);
    min-block-size: var(--studio-control-height);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    border-radius: var(--studio-radius-control);
    white-space: normal;
    text-align: start;
    line-height: var(--studio-line-height-condensed);
  }
  .quick-action-btn svg {
    inline-size: var(--studio-icon-size-lg);
    block-size: var(--studio-icon-size-lg);
    fill: currentColor;
    flex-shrink: 0;
  }

  /* WAI-ARIA 1.2 searchable entity combobox */
  .combobox {
    position: relative;
    display: flex;
    flex-direction: column;
    min-inline-size: 0;
  }
  .combobox-input-wrap {
    position: relative;
    display: flex;
    align-items: center;
    inline-size: 100%;
  }
  .combobox-input-wrap > input[role="combobox"] {
    inline-size: 100%;
    padding-inline-end: calc(var(--studio-control-height-compact) + var(--studio-space-2));
  }
  .combobox-clear {
    position: absolute;
    inset-inline-end: var(--studio-space-1);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    inline-size: var(--studio-control-height-compact);
    block-size: var(--studio-control-height-compact);
    padding: 0;
    border: none;
    border-radius: 50%;
    background: transparent;
    color: var(--studio-text-secondary);
    font: inherit;
    cursor: pointer;
  }
  .combobox-clear:hover {
    background: var(--studio-hover);
    color: var(--studio-text);
  }
  .combobox-listbox {
    position: fixed;
    inset: auto;
    top: var(--combobox-top, 0px);
    left: var(--combobox-left, 0px);
    inline-size: var(--combobox-width, var(--studio-field-width));
    max-inline-size: calc(100vw - var(--studio-space-4));
    max-block-size: var(--combobox-max-h, var(--studio-combobox-max-h));
    z-index: 45;
    margin: 0;
    padding: var(--studio-space-1);
    list-style: none;
    overflow-y: auto;
    overscroll-behavior: contain;
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-popup-bg);
    color: var(--studio-text);
    box-shadow: var(--studio-overlay-shadow);
  }
  .combobox-option {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-2);
    min-block-size: var(--studio-control-height);
    padding-block: var(--studio-space-1);
    padding-inline: var(--studio-space-2);
    border-radius: var(--studio-radius-field);
    cursor: pointer;
  }
  .combobox-option:hover,
  .combobox-option.active {
    background: var(--studio-hover);
  }
  .combobox-option[aria-selected="true"] {
    background: var(--studio-nav-active-bg);
    color: var(--studio-nav-active-text);
  }
  .combobox-option-main {
    display: flex;
    flex-direction: column;
    min-inline-size: 0;
    flex: 1;
  }
  .combobox-option-title {
    font-weight: var(--studio-weight-medium);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .combobox-option-id {
    color: var(--studio-text-secondary);
    font-family: var(--studio-font-code);
    font-size:var(--studio-font-caption);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .combobox-option-chips {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-1);
    flex-shrink: 0;
  }
  .combobox-empty,
  .combobox-footer {
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-2);
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-caption);
  }
  .combobox-footer {
    border-block-start: 1px solid var(--studio-divider);
  }

  /* Pointer drag-and-drop & keyboard sortable rows */
  .sortable-list {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
  }
  .sortable-row {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    transition: border-color 0.12s ease, opacity 0.12s ease, background-color 0.12s ease;
  }
  .sortable-row.dragging,
  .pill.dragging {
    opacity: 0.65;
    border-color: var(--studio-primary);
    box-shadow: var(--studio-handoff-ring);
  }
  .sortable-row.drag-over-before {
    border-block-start: 2px solid var(--studio-primary);
  }
  .sortable-row.drag-over-after {
    border-block-end: 2px solid var(--studio-primary);
  }
  .pill.drag-over-before {
    box-shadow: inset 2px 0 0 var(--studio-primary);
  }
  .pill.drag-over-after {
    box-shadow: inset -2px 0 0 var(--studio-primary);
  }
  :host(:dir(rtl)) .pill.drag-over-before {
    box-shadow: inset -2px 0 0 var(--studio-primary);
  }
  :host(:dir(rtl)) .pill.drag-over-after {
    box-shadow: inset 2px 0 0 var(--studio-primary);
  }
  .drag-handle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
    padding: 0;
    border: none;
    border-radius: var(--studio-radius-field);
    background: transparent;
    color: var(--studio-text-secondary);
    font: inherit;
    line-height: 1;
    cursor: grab;
    touch-action: none;
    -webkit-user-select: none;
    user-select: none;
    flex-shrink: 0;
  }
  .drag-handle:hover {
    background: var(--studio-hover);
    color: var(--studio-text);
  }
  .drag-handle:active {
    cursor: grabbing;
  }
  .sortable-row-content {
    flex: 1;
    min-inline-size: 0;
  }
  .sortable-row-actions {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-1);
    min-inline-size: 0;
    max-inline-size: 100%;
  }
  .sortable-row-stacked {
    flex-direction: column;
    align-items: stretch;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-3);
  }
  .sortable-row-head {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    inline-size: 100%;
  }
  .sortable-row-title {
    flex: 1 1 auto;
    min-inline-size: 0;
  }
  .sortable-row-stacked > .sortable-row-content {
    inline-size: 100%;
  }

  @container (max-width: 520px) {
    .settings-row { grid-template-columns: minmax(0, 1fr); }
    .settings-row + .settings-row { border-block-start: 1px solid var(--studio-divider); }
    .settings-row-control { justify-content: flex-start; }
    .settings-row-control select,
    .settings-row-control .combobox,
    .settings-row-control input[type="text"],
    .settings-row-control input[type="search"],
    .settings-row-control input[type="password"] {
      inline-size: 100%;
    }
  }
  @container (max-width: 360px) {
    .quick-action-grid { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 860px) {
    .settings-row { grid-template-columns: minmax(0, 1fr); }
    .settings-row + .settings-row { border-block-start: 1px solid var(--studio-divider); }
    .settings-row-control { justify-content: flex-start; }
    .settings-row-control select,
    .settings-row-control .combobox,
    .settings-row-control input[type="text"],
    .settings-row-control input[type="search"],
    .settings-row-control input[type="password"] {
      inline-size: 100%;
    }
  }
  @media (pointer: coarse) {
    select,
    input[type="text"],
    input[type="search"],
    input[type="number"],
    input[type="time"],
    input[type="password"],
    textarea {
      font-size:var(--studio-input-font-size);
    }
    .btn-icon,
    input[type="color"],
    .combobox-clear,
    .btn-compact,
    .pill-move,
    .pill-toggle,
    .drag-handle,
    .collection-chip-action,
    .crop-filmstrip-remove {
      min-inline-size: var(--studio-control-height-compact);
      min-block-size: var(--studio-control-height-compact);
    }
  }
  @media (max-width: 480px) {
    .list-row { flex-wrap: wrap; }
    .list-row-head { flex-wrap: wrap; }
    .list-row-main { grid-template-columns: minmax(0, 1fr); inline-size: 100%; }
  }
`;var Ns=B`
  .kv-list { display: flex; flex-direction: column; gap: 0; }
  .kv-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-3);
    min-block-size: var(--studio-control-height);
    padding-block: var(--studio-space-1);
    padding-inline: 0;
  }
  .kv-row > span:first-child { color: var(--studio-text-secondary); }
  .kv-row > strong, .kv-value {
    font-weight: var(--studio-weight-medium);
    font-variant-numeric: tabular-nums;
    text-align: end;
  }
  button.kv-row {
    inline-size: 100%;
    border: none;
    border-radius: var(--studio-radius-control);
    background: transparent;
    color: inherit;
    font: inherit;
    text-align: start;
    cursor: pointer;
  }
  button.kv-row:hover { background: var(--studio-hover); }
  button.kv-row > strong::after {
    content: " ›";
    content: " ›" / "";
    color: var(--studio-text-secondary);
    font-weight: var(--studio-weight-regular);
  }
  :host(:dir(rtl)) button.kv-row > strong::after {
    content: " ‹";
    content: " ‹" / "";
  }

  .table-wrap {
    position: relative;
    inline-size: 100%;
    overflow-x: auto;
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
  }
  .table-wrap:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }
  table.data-table {
    inline-size: 100%;
    border-collapse: collapse;
    text-align: start;
  }
  table.data-table th {
    padding: 0;
    border-block-end: 1px solid var(--studio-divider);
    white-space: nowrap;
  }
  .sort-btn {
    inline-size: 100%;
    padding: var(--studio-space-3);
    border: none;
    background: transparent;
    color: var(--studio-text-secondary);
    font: inherit;
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    text-align: start;
    cursor: pointer;
  }
  .sort-btn:hover { color: var(--studio-text); }
  th[aria-sort="ascending"] .sort-btn,
  th[aria-sort="descending"] .sort-btn {
    color: var(--studio-primary-text);
  }
  table.data-table td,
  table.data-table tbody th {
    padding: var(--studio-space-3);
    border-block-end: 1px solid var(--studio-divider);
    white-space: nowrap;
    text-align: start;
  }
  table.data-table tbody tr:last-child td,
  table.data-table tbody tr:last-child th { border-block-end: none; }
  table.data-table tbody tr { cursor: pointer; }
  table.data-table tbody tr:hover,
  table.data-table tbody tr:focus-within,
  table.data-table tbody tr:focus-visible {
    background: var(--studio-hover);
  }
  th.col-name,
  td.col-name { font-weight: var(--studio-weight-medium); }
  table.data-table a { color: inherit; text-decoration: none; border-radius: var(--studio-radius-field); }
  table.data-table a:hover { text-decoration: underline; }
  table.data-table a:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
    text-decoration: underline;
  }
  td.col-open { color: var(--studio-text-secondary); text-align: end; }
  :host(:dir(rtl)) .col-open-chevron {
    display: inline-block;
    transform: scaleX(-1);
  }

  /* WCAG 2.2 AA >= 4.5:1 semantic chips */
  .chip {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
    min-block-size: var(--studio-chip-min-height);
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .chip-primary {
    background: var(--studio-chip-primary-bg);
    color: var(--studio-chip-primary-text);
  }
  .chip-success {
    background: var(--studio-chip-success-bg);
    color: var(--studio-chip-success-text);
  }
  .chip-warning {
    background: var(--studio-chip-warning-bg);
    color: var(--studio-chip-warning-text);
  }
  .chip-error {
    background: var(--studio-chip-danger-bg);
    color: var(--studio-chip-danger-text);
  }
  .status-dot {
    display: inline-block;
    inline-size: 8px;
    block-size: 8px;
    margin-inline-end: var(--studio-space-2);
    border-radius: 50%;
    background: var(--studio-text-disabled);
  }
  .chip > .status-dot { margin-inline-end: var(--studio-space-1); }
  .status-dot.online { background: var(--studio-success); }
  .status-dot.update { background: var(--studio-warning); }

  .status-tiles {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: var(--studio-space-2);
  }
  @container (max-width: 680px) {
    .status-tiles {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  @container (max-width: 260px) {
    .status-tiles {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  .status-tile {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: var(--studio-space-1);
    padding: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: inherit;
    font: inherit;
    text-align: start;
  }
  button.status-tile {
    cursor: pointer;
    transition: background-color 0.15s ease-out, border-color 0.15s ease-out;
  }
  button.status-tile:hover {
    background: var(--studio-hover);
    border-color: var(--studio-primary);
  }
  button.status-tile:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }
  .status-tile-head {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height-condensed);
  }
  .status-tile-head svg {
    inline-size: var(--studio-icon-size-md);
    block-size: var(--studio-icon-size-md);
    fill: currentColor;
    flex-shrink: 0;
  }
  .status-tile-value {
    margin-block-start: var(--studio-space-1);
    font-size:var(--studio-font-section);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height-condensed);
    font-variant-numeric: tabular-nums;
    overflow-wrap: anywhere;
  }
  .status-tile-meta {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
    line-height: var(--studio-line-height-condensed);
  }
  .status-tile > .signal-track { margin-block-start: var(--studio-space-1); }
  @container (max-width: 420px) {
    .status-tile {
      gap: 0;
      padding-block: var(--studio-space-2);
      padding-inline: var(--studio-space-3);
    }
    .status-tile-head { gap: var(--studio-space-1); }
    .status-tile-value {
      margin-block-start: var(--studio-space-1);
      font-size:var(--studio-font-body);
    }
    .status-tile-meta {
      margin-block-start: var(--studio-space-1);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
  }

  details.overview-box {
    inline-size: 100%;
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: inherit;
  }
  details.overview-box > summary {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: var(--studio-space-1);
    padding-block: var(--studio-space-3);
    padding-inline: var(--studio-space-4);
    border-radius: var(--studio-radius-control);
    list-style: none;
    cursor: pointer;
    transition: background-color 0.15s ease-out;
  }
  details.overview-box > summary::-webkit-details-marker { display: none; }
  details.overview-box > summary:hover { background: var(--studio-hover); }
  details.overview-box[open] > summary {
    border-end-start-radius: 0;
    border-end-end-radius: 0;
    border-block-end: 1px solid var(--studio-divider);
  }
  .overview-box-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-2);
    inline-size: 100%;
  }
  .overview-box-title {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-2);
    min-inline-size: 0;
    font-size:var(--studio-font-body);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height-condensed);
  }
  .overview-box-title > span:last-child {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .overview-box-end {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-2);
    min-inline-size: 0;
    flex-shrink: 0;
    max-inline-size: 55%;
  }
  .overview-box-summary {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
    line-height: var(--studio-line-height-condensed);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .overview-box-chevron {
    color: var(--studio-text-secondary);
    font-weight: var(--studio-weight-regular);
    flex-shrink: 0;
  }
  @media (prefers-reduced-motion: no-preference) {
    .overview-box-chevron {
      transition: transform 0.15s ease;
    }
  }
  details.overview-box[open] > summary .overview-box-chevron {
    transform: rotate(180deg);
  }
  .overview-box-body {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-3);
    padding-inline: var(--studio-space-4);
  }
  .overview-box-links {
    display: inline-flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: var(--studio-space-1);
  }
  .overview-box-actions {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    padding-block-start: var(--studio-space-1);
  }

  .ble-proxy-row {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    padding-block: var(--studio-space-3);
    padding-inline: var(--studio-space-4);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
  }
  .ble-proxy-row-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .ble-proxy-row-title {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-2);
    min-inline-size: 0;
    font-size:var(--studio-font-body);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height-condensed);
  }
  .ble-proxy-row-title > .status-dot {
    margin-inline-end: 0;
    flex-shrink: 0;
  }
  .ble-proxy-row-metric {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .ble-proxy-row-meta {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
    line-height: var(--studio-line-height-condensed);
  }
  .ble-proxy-row > .signal-track { margin-block-start: var(--studio-space-1); }

  /* >= 32px WCAG 2.2 AA pill targets & sortable pills */
  .pill-list {
    display: flex;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .pill {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-1);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    font: inherit;
    font-size:var(--studio-font-secondary);
    font-weight: var(--studio-weight-medium);
  }
  .pill.enabled {
    border-color: var(--studio-primary);
    background: var(--studio-chip-primary-bg);
    color: var(--studio-chip-primary-text);
  }
  .pill-move {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
    padding: 0;
    border: none;
    border-radius: var(--studio-radius-pill);
    background: transparent;
    color: inherit;
    font: inherit;
    cursor: pointer;
  }
  .pill-move:hover:not(:disabled) {
    background: var(--studio-hover);
    color: var(--studio-primary-text);
  }
  .pill-move:disabled { opacity: 0.4; cursor: not-allowed; }
  :host(:dir(rtl)) .pill-move {
    transform: scaleX(-1);
  }
  .pill-toggle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border: none;
    border-radius: var(--studio-radius-pill);
    background: transparent;
    color: inherit;
    font: inherit;
    cursor: pointer;
  }
  .pill-toggle:disabled { opacity: 0.5; cursor: not-allowed; }
  .pill .drag-handle {
    border-radius: var(--studio-radius-pill);
    color: inherit;
  }

  .swatch {
    display: inline-block;
    inline-size: var(--studio-icon-size-xl);
    block-size: var(--studio-icon-size-xl);
    border-radius: 50%;
    border: 1px solid var(--studio-divider);
    background: var(--swatch-color, var(--studio-primary));
    flex-shrink: 0;
  }

  /* BLE rows & upload progress */
  #card-ble-calibration {
    scroll-margin-block-start: calc(var(--studio-header-height) + var(--studio-space-4));
  }
  .calibrate-target-box {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-3);
    padding: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    transition: border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease;
  }
  .calibrate-target-box.handoff-active {
    border-color: var(--studio-primary);
    box-shadow: var(--studio-handoff-ring);
    background: var(--studio-primary-tint);
  }
  .calibrate-handoff-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-2);
    font-weight: var(--studio-weight-medium);
  }
  .signal-row {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
  }
  .signal-row.winner { border-color: var(--studio-primary); }
  .proxy-trim-details { padding-block-start: var(--studio-space-2); }
  .proxy-trim-details > summary {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
  }
  .proxy-trim-details[open] > summary,
  .proxy-trim-details > summary:hover {
    color: var(--studio-text);
  }
  .proxy-trim-body {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding-block-start: var(--studio-space-2);
  }
  .signal-row-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .signal-row-title {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .signal-meta { color: var(--studio-text-secondary); font-size:var(--studio-font-secondary); }
  .signal-track, .upload-progress {
    block-size: 6px;
    border-radius: var(--studio-radius-pill);
    background: var(--studio-surface-alt);
    overflow: hidden;
  }
  progress.upload-progress {
    inline-size: 100%;
    appearance: none;
    border: none;
  }
  progress.upload-progress::-webkit-progress-bar {
    background: var(--studio-surface-alt);
    border-radius: var(--studio-radius-pill);
  }
  progress.upload-progress::-webkit-progress-value {
    background: var(--studio-primary);
    border-radius: var(--studio-radius-pill);
  }
  progress.upload-progress::-moz-progress-bar {
    background: var(--studio-primary);
    border-radius: var(--studio-radius-pill);
  }
  .signal-fill {
    inline-size: var(--signal-pct, 0%);
    block-size: 100%;
    background: var(--studio-primary);
  }
  @media (prefers-reduced-motion: no-preference) {
    .signal-fill {
      transition: inline-size 0.25s ease;
    }
  }
  .signal-fill.low { background: var(--studio-error); }

  /* Photo Library, Collection Filter Strip, Bulk Toolbar & Compact Pool Previews (D-072) */
  .photo-upload-status {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-2);
    font-size:var(--studio-font-secondary);
    color: var(--studio-text-secondary);
  }
  .photo-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .photo-toolbar-start,
  .photo-toolbar-end {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .photo-search-input {
    min-inline-size: 200px;
    flex: 1 1 220px;
  }
  .collection-strip {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .collection-chip-wrap {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-1);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
  }
  .collection-chip-wrap.active {
    border-color: var(--studio-primary);
    background: var(--studio-chip-primary-bg);
    color: var(--studio-chip-primary-text);
  }
  .collection-chip-btn {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border: none;
    border-radius: var(--studio-radius-pill);
    background: transparent;
    color: inherit;
    font: inherit;
    font-size:var(--studio-font-secondary);
    font-weight: var(--studio-weight-medium);
    cursor: pointer;
  }
  .collection-chip-action {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
    padding: 0;
    border: none;
    border-radius: var(--studio-radius-pill);
    background: transparent;
    color: inherit;
    cursor: pointer;
  }
  .collection-chip-action:hover {
    background: var(--studio-hover);
  }
  .collection-chip-action svg {
    inline-size: var(--studio-icon-size-sm);
    block-size: var(--studio-icon-size-sm);
    fill: currentColor;
  }
  .photo-bulk-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    border: 1px solid var(--studio-primary);
    border-radius: var(--studio-radius-control);
    background: var(--studio-primary-tint);
  }
  .photo-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(168px, 1fr));
    gap: var(--studio-space-3);
  }
  .photo-grid > .empty-state {
    grid-column: 1 / -1;
  }
  .photo-tile {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding: var(--studio-space-2);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    content-visibility: auto;
    contain-intrinsic-size: auto 180px auto 220px;
    transition: border-color 0.15s ease, background-color 0.15s ease, box-shadow 0.15s ease;
  }
  .photo-tile:hover {
    border-color: var(--studio-primary);
  }
  .photo-tile.selected {
    border-color: var(--studio-primary);
    background: var(--studio-primary-tint);
    box-shadow: var(--studio-photo-ring-selected);
  }
  .photo-tile-thumb-btn {
    position: relative;
    display: block;
    inline-size: 100%;
    padding: 0;
    border: none;
    border-radius: var(--studio-radius-control);
    background: var(--studio-media-bg);
    overflow: hidden;
    cursor: pointer;
    aspect-ratio: 1 / 1;
    line-height: 0;
  }
  .photo-tile-thumb-btn.circle {
    border-radius: 50%;
  }
  .photo-tile-thumb-btn:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }
  .photo-tile-img {
    inline-size: 100%;
    block-size: 100%;
    object-fit: cover;
    display: block;
  }
  .photo-tile-check-badge {
    position: absolute;
    inset-block-start: var(--studio-space-2);
    inset-inline-start: var(--studio-space-2);
    z-index: 2;
    inline-size: 24px;
    block-size: 24px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: var(--studio-radius-field);
    border: 2px solid var(--studio-photo-badge-text);
    background: var(--studio-photo-badge-bg);
    color: var(--studio-photo-badge-text);
    pointer-events: none;
  }
  .photo-tile.selected .photo-tile-check-badge {
    border-color: var(--studio-primary);
    background: var(--studio-btn-accent-bg);
    color: var(--studio-btn-accent-text);
  }
  .photo-tile-check-badge svg {
    inline-size: var(--studio-icon-size-md);
    block-size: var(--studio-icon-size-md);
    fill: currentColor;
  }
  .photo-tile-badge {
    position: absolute;
    inset-block-end: var(--studio-space-1);
    inset-inline-end: var(--studio-space-1);
    padding-block: 2px;
    padding-inline: var(--studio-space-2);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-photo-badge-bg);
    color: var(--studio-photo-badge-text);
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height-condensed);
  }
  .photo-tile-meta {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
  }
  .photo-tile-name {
    font-size:var(--studio-font-secondary);
    font-weight: var(--studio-weight-medium);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .photo-tile-sub {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-1);
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-caption);
  }
  .photo-pagination {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    padding-block-start: var(--studio-space-2);
    border-block-start: 1px solid var(--studio-divider);
  }
  .photo-pool-preview {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--studio-space-3);
    padding: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
  }
  .photo-pool-thumbs {
    display: flex;
    align-items: center;
    gap: var(--studio-space-1);
    flex-shrink: 0;
  }
  .photo-pool-thumb {
    inline-size: var(--studio-photo-pool-thumb-size);
    block-size: var(--studio-photo-pool-thumb-size);
    object-fit: cover;
    border-radius: var(--studio-radius-control);
    border: 1px solid var(--studio-divider);
    background: var(--studio-media-bg);
  }
  .photo-pool-thumb.circle {
    border-radius: 50%;
  }
  .photo-pool-info {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
    flex: 1 1 160px;
  }
  .photo-pool-title {
    font-weight: var(--studio-weight-medium);
    overflow-wrap: break-word;
  }
  .photo-pool-meta {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
    overflow-wrap: break-word;
  }
  .photo-pool-actions {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    min-inline-size: 0;
    max-inline-size: 100%;
  }
  .cam-preview {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
  }
  .cam-preview img {
    inline-size: 100%;
    max-inline-size: var(--studio-cam-preview-max-w);
    aspect-ratio: 16 / 9;
    object-fit: cover;
    border-radius: var(--studio-radius-control);
    background: var(--studio-media-bg);
  }
  .log-output {
    max-block-size: var(--studio-log-max-height);
    margin: 0;
    padding: var(--studio-space-3);
    overflow: auto;
    scrollbar-gutter: stable;
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    white-space: pre-wrap;
  }

  /* Empty, loading, alerts, toast, & shadow-safe offscreen helpers */
  .empty-state {
    padding-block: var(--studio-space-3);
    padding-inline: 0;
    color: var(--studio-text-secondary);
  }
  .loading-state {
    display: flex;
    align-items: center;
    gap: var(--studio-space-3);
    padding-block: var(--studio-space-5);
    padding-inline: 0;
    color: var(--studio-text-secondary);
  }
  .loading-state::before {
    content: "";
    inline-size: var(--studio-icon-size-xl);
    block-size: var(--studio-icon-size-xl);
    border: 2px solid var(--studio-divider);
    border-block-start-color: var(--studio-primary);
    border-radius: 50%;
  }
  @media (prefers-reduced-motion: no-preference) {
    .loading-state::before {
      animation: studio-spin 0.8s linear infinite;
    }
  }
  .studio-root:not(.is-loading) #studio-loading { display: none; }
  @keyframes studio-spin { to { transform: rotate(360deg); } }

  .alert {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-3);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-4);
    border-radius: var(--studio-radius-field);
    background: var(--studio-info-tint);
  }
  .alert-info {
    background: var(--studio-info-tint);
    border: 1px solid var(--studio-info);
  }
  .alert-error { background: var(--studio-error-tint); }
  .alert-warning { background: var(--studio-warning-tint); }
  .alert-body {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
  }
  .alert-list {
    margin: 0;
    padding-inline-start: var(--studio-space-5);
  }
  .toast {
    position: fixed;
    inset: auto;
    inset-inline: 0;
    inset-block-end: var(--studio-space-5);
    margin-inline: auto;
    margin-block: 0;
    border: none;
    inline-size: fit-content;
    z-index: 50;
    display: flex;
    align-items: center;
    gap: var(--studio-space-3);
    max-inline-size: min(560px, calc(100vw - 32px));
    padding-block: var(--studio-space-3);
    padding-inline: var(--studio-space-4);
    border-radius: var(--studio-radius-field);
    background: var(--studio-toast-bg);
    color: var(--studio-toast-text);
    box-shadow: var(--studio-overlay-shadow);
  }
  .toast.error { background: var(--studio-danger-loud-bg); color: var(--studio-danger-loud-text); }
  .toast .btn-text { color: inherit; }
  .toast .btn-text:hover:not(:disabled) { background: var(--studio-toast-btn-hover); }
  .toast.error .btn-text:hover:not(:disabled) { background: var(--studio-toast-error-btn-hover); }
  .offscreen,
  .sr-only {
    position: absolute;
    inline-size: 1px;
    block-size: 1px;
    padding: 0;
    margin: 0;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
    border: 0;
  }
`;var Us=B`
  dialog.studio-dialog {
    inline-size: min(460px, calc(100vw - 32px));
    max-block-size: calc(100dvh - 32px);
    padding: var(--studio-space-5);
    border: none;
    border-radius: var(--studio-radius-dialog);
    background: var(--studio-surface);
    color: var(--studio-text);
    box-shadow: var(--studio-overlay-shadow);
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-gutter: stable;
  }
  dialog.studio-dialog::backdrop {
    background: var(--studio-scrim);
  }
  dialog.studio-dialog.confirm-dialog {
    inline-size: min(480px, calc(100vw - 32px));
  }
  dialog.studio-dialog .sr-only {
    inset-block-start: 0;
    inset-inline-start: 0;
    pointer-events: none;
  }
  .dialog-body {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-3);
    container-type: inline-size;
    overscroll-behavior: contain;
  }
  .dialog-header-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .dialog-title {
    font-size:var(--studio-font-card-title);
    font-weight: var(--studio-weight-regular);
    line-height: var(--studio-line-height-condensed);
    text-wrap: balance;
  }
  .dialog-text { color: var(--studio-text-secondary); }
  .dialog-actions {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    margin-block-start: var(--studio-space-2);
  }
  .dialog-actions.with-secondary {
    justify-content: space-between;
  }
  .dialog-actions-end {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    margin-inline-start: auto;
  }

  dialog.studio-dialog.shortcut-dialog {
    inline-size: min(560px, calc(100vw - 32px));
  }
  dialog.studio-dialog.grid-editor-dialog {
    inline-size: var(--studio-grid-dialog-width);
  }
  dialog.studio-dialog.photo-dialog {
    inline-size: min(680px, calc(100vw - 32px));
  }
  .crop-dropzone {
    inline-size: 100%;
    font: inherit;
    color: inherit;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: var(--studio-space-2);
    padding: var(--studio-space-5);
    border: 2px dashed var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    text-align: center;
    cursor: pointer;
    transition: border-color 0.15s ease, background-color 0.15s ease;
  }
  .crop-dropzone.dragging,
  .crop-dropzone:hover {
    border-color: var(--studio-primary);
    background: var(--studio-dropzone-bg);
  }
  .crop-stage-wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--studio-space-2);
    padding: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-surface-alt);
  }
  .crop-canvas {
    max-inline-size: 100%;
    block-size: auto;
    border-radius: var(--studio-radius-control);
    border: 1px solid var(--studio-divider);
    background: var(--studio-media-bg);
    cursor: grab;
    touch-action: none;
    display: block;
  }
  .crop-canvas.dragging {
    cursor: grabbing;
  }
  .crop-canvas:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }
  .crop-canvas.round {
    border-radius: 50%;
  }
  .crop-controls-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-3);
    inline-size: 100%;
  }
  .crop-zoom-control {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
    flex: 1 1 200px;
  }
  .crop-zoom-control input[type="range"] {
    flex: 1;
    min-inline-size: 120px;
  }
  .crop-filmstrip {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
    overflow-x: auto;
    overscroll-behavior-inline: contain;
    padding-block: var(--studio-space-1);
    inline-size: 100%;
  }
  .crop-filmstrip-item {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--studio-space-1);
    padding: var(--studio-space-1);
    border: 2px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    cursor: pointer;
    flex-shrink: 0;
  }
  .crop-filmstrip-item.active {
    border-color: var(--studio-primary);
    background: var(--studio-primary-tint);
  }
  .crop-filmstrip-btn {
    padding: 0;
    border: none;
    background: transparent;
    border-radius: var(--studio-radius-control);
    cursor: pointer;
    line-height: 0;
  }
  .crop-filmstrip-btn:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }
  .crop-filmstrip-thumb {
    inline-size: var(--studio-filmstrip-thumb-size);
    block-size: var(--studio-filmstrip-thumb-size);
    object-fit: cover;
    border-radius: var(--studio-radius-field);
    background: var(--studio-media-bg);
    display: block;
  }
  .crop-filmstrip-remove {
    position: absolute;
    inset-block-start: -6px;
    inset-inline-end: -6px;
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
    border-radius: var(--studio-radius-pill);
    border: 1px solid var(--studio-divider);
    background: var(--studio-surface);
    color: var(--studio-text);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    padding: 0;
    font-size:var(--studio-font-caption);
  }
  .crop-filmstrip-remove:hover {
    background: var(--studio-danger-tonal-bg);
    color: var(--studio-danger-tonal-text);
    border-color: var(--studio-error);
  }
  .media-breadcrumbs {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-1);
    padding-block: var(--studio-space-1);
  }
  .media-folder-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: var(--studio-space-2);
  }
  .media-folder-btn {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: var(--studio-text);
    font: inherit;
    text-align: start;
    cursor: pointer;
    min-inline-size: 0;
  }
  .media-folder-btn:hover {
    border-color: var(--studio-primary);
    background: var(--studio-hover);
  }
  .media-folder-btn span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .media-scroll-area {
    max-block-size: var(--studio-media-scroll-max-h);
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: var(--studio-space-1);
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-3);
  }
  .photo-picker-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(128px, 1fr));
    gap: var(--studio-space-2);
    max-block-size: var(--studio-photo-picker-max-h);
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: var(--studio-space-1);
  }
  .photo-picker-item {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--studio-space-1);
    padding: var(--studio-space-2);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: inherit;
    font: inherit;
    cursor: pointer;
    text-align: center;
  }
  .photo-picker-item:hover {
    border-color: var(--studio-primary);
  }
  .photo-picker-item.selected {
    border-color: var(--studio-primary);
    background: var(--studio-primary-tint);
    box-shadow: var(--studio-photo-ring-selected);
  }
  .photo-picker-thumb {
    inline-size: var(--studio-photo-picker-thumb-size);
    block-size: var(--studio-photo-picker-thumb-size);
    object-fit: cover;
    border-radius: var(--studio-radius-control);
    border: 1px solid var(--studio-divider);
    background: var(--studio-media-bg);
  }
  .photo-picker-thumb.circle {
    border-radius: 50%;
  }
  .photo-picker-name {
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    inline-size: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .dock-row {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    flex-wrap: wrap;
  }
  .dock-row .shortcut-item-info {
    flex: 1 1 180px;
  }
  .dock-row .shortcut-item-title,
  .dock-row .shortcut-item-meta {
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .dock-row.shortcut-item-locked {
    border-style: dashed;
    background: transparent;
  }
  .dock-row.shortcut-item-locked .shortcut-icon-badge,
  .dock-row.shortcut-item-hidden .shortcut-icon-badge {
    background: var(--studio-surface-alt);
    color: var(--studio-text-secondary);
  }
  .shortcut-icon-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    inline-size: var(--studio-control-height-compact);
    block-size: var(--studio-control-height-compact);
    border-radius: var(--studio-radius-pill);
    border: 1px solid var(--studio-badge-glass-border);
    background: var(--studio-badge-glass-bg);
    color: var(--studio-badge-glass-fg);
    flex-shrink: 0;
    transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
  }
  .shortcut-icon-badge.accent-primary {
    background: var(--studio-badge-glass-primary-bg);
    color: var(--studio-badge-glass-primary-fg);
    border-color: var(--studio-badge-glass-primary-border);
  }
  .shortcut-icon-badge.accent-gold {
    background: var(--studio-badge-glass-gold-bg);
    color: var(--studio-badge-glass-gold-fg);
    border-color: var(--studio-badge-glass-gold-border);
  }
  .shortcut-icon-badge.accent-green {
    background: var(--studio-badge-glass-green-bg);
    color: var(--studio-badge-glass-green-fg);
    border-color: var(--studio-badge-glass-green-border);
  }
  .shortcut-icon-badge.accent-red {
    background: var(--studio-badge-glass-red-bg);
    color: var(--studio-badge-glass-red-fg);
    border-color: var(--studio-badge-glass-red-border);
  }
  .shortcut-icon-badge.accent-orange {
    background: var(--studio-badge-glass-orange-bg);
    color: var(--studio-badge-glass-orange-fg);
    border-color: var(--studio-badge-glass-orange-border);
  }
  .shortcut-icon-badge.accent-custom {
    background: color-mix(in srgb, var(--tile-custom-accent) 18%, var(--studio-surface));
    color: var(--studio-text);
    border-color: color-mix(in srgb, var(--tile-custom-accent) 45%, transparent);
  }
  .shortcut-icon-badge.badge-inverted {
    background: var(--studio-badge-inv-bg);
    color: var(--studio-badge-inv-fg);
    border-color: transparent;
  }
  .shortcut-icon-badge.badge-inverted.accent-primary {
    background: var(--studio-badge-inv-primary-bg);
    color: var(--studio-badge-inv-primary-fg);
    border-color: transparent;
  }
  .shortcut-icon-badge.badge-inverted.accent-gold {
    background: var(--studio-badge-inv-gold-bg);
    color: var(--studio-badge-inv-gold-fg);
    border-color: transparent;
  }
  .shortcut-icon-badge.badge-inverted.accent-green {
    background: var(--studio-badge-inv-green-bg);
    color: var(--studio-badge-inv-green-fg);
    border-color: transparent;
  }
  .shortcut-icon-badge.badge-inverted.accent-red {
    background: var(--studio-badge-inv-red-bg);
    color: var(--studio-badge-inv-red-fg);
    border-color: transparent;
  }
  .shortcut-icon-badge.badge-inverted.accent-orange {
    background: var(--studio-badge-inv-orange-bg);
    color: var(--studio-badge-inv-orange-fg);
    border-color: transparent;
  }
  .shortcut-icon-badge.badge-inverted.accent-custom {
    background: var(--tile-custom-accent);
    color: var(--tile-custom-accent-fg);
    border-color: transparent;
  }
  .shortcut-picker-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .shortcut-picker-status {
    flex: 1 1 200px;
    min-inline-size: 0;
  }
  .shortcut-style-filter {
    flex-shrink: 0;
  }
  .shortcut-badge-style {
    align-self: flex-start;
  }
  .shortcut-accent-pills {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-1);
  }
  .accent-pill-btn {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text);
    font: inherit;
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    cursor: pointer;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
  }
  .accent-pill-btn:hover {
    background: var(--studio-hover);
    border-color: var(--studio-primary);
  }
  .accent-pill-btn[aria-checked="true"] {
    background: var(--studio-btn-tonal-bg);
    color: var(--studio-btn-tonal-text);
    border-color: var(--studio-primary);
    box-shadow: var(--studio-handoff-ring);
  }
  .accent-swatch-dot {
    inline-size: var(--studio-swatch-dot-size);
    block-size: var(--studio-swatch-dot-size);
    border-radius: var(--studio-radius-pill);
    border: 1px solid transparent;
    flex-shrink: 0;
  }
  .accent-swatch-dot.swatch-default {
    background: var(--studio-badge-glass-bg);
    border-color: var(--studio-text-secondary);
  }
  .accent-swatch-dot.swatch-primary {
    background: var(--studio-accent-dot-primary);
  }
  .accent-swatch-dot.swatch-gold {
    background: var(--studio-accent-dot-gold);
  }
  .accent-swatch-dot.swatch-green {
    background: var(--studio-accent-dot-green);
  }
  .accent-swatch-dot.swatch-red {
    background: var(--studio-accent-dot-red);
  }
  .accent-swatch-dot.swatch-orange {
    background: var(--studio-accent-dot-orange);
  }
  .accent-swatch-dot.swatch-custom {
    background: var(--swatch-color);
    border-color: var(--studio-divider);
  }
  .shortcut-custom-accent-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    margin-block-start: var(--studio-space-1);
  }
  .shortcut-custom-accent-row input[type="color"] {
    inline-size: var(--studio-control-height-compact);
    block-size: var(--studio-control-height-compact);
    padding: 0;
    border: var(--studio-grid-border-w) solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: none;
    cursor: pointer;
    flex-shrink: 0;
  }
  .shortcut-custom-accent-row input[type="text"] {
    inline-size: var(--studio-color-hex-width);
    font-family: var(--studio-font-code);
    text-align: center;
  }
  .shortcut-item-info {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
    flex: 1;
  }
  .shortcut-item-title {
    font-weight: var(--studio-weight-medium);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .shortcut-item-meta {
    font-size:var(--studio-font-secondary);
    color: var(--studio-text-secondary);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .shortcut-toolbar {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .shortcut-icon-row {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
  }
  .shortcut-icon-row input[type="text"] {
    flex: 1;
    min-inline-size: 0;
  }
  .mdi-picker-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(40px, 1fr));
    gap: var(--studio-space-1);
    max-block-size: var(--studio-mdi-grid-max-h);
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: var(--studio-space-2);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
  }
  .mdi-picker-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-block-size: var(--studio-control-height);
    border: 1px solid transparent;
    border-radius: var(--studio-radius-control);
    background: transparent;
    color: var(--studio-text);
    cursor: pointer;
  }
  .mdi-picker-btn:hover { background: var(--studio-hover); }
  .mdi-picker-btn.selected {
    background: var(--studio-chip-primary-bg);
    border-color: var(--studio-primary);
    color: var(--studio-chip-primary-text);
  }
  .color-wheel { display: flex; justify-content: center; }
  .color-wheel canvas { border-radius: 50%; cursor: crosshair; touch-action: none; }
  .color-hex-row {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: var(--studio-space-2);
  }
  .color-hex-row input[type="text"] {
    inline-size: var(--studio-color-hex-width);
    font-family: var(--studio-font-code);
    text-align: center;
  }
  .color-hex-row input[type="color"] {
    inline-size: var(--studio-control-height);
    block-size: var(--studio-control-height);
    padding: 0;
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: none;
    cursor: pointer;
  }

  /* Visual Pinned Tile-Grid Page Editor (D-086) */
  .pinned-grid-editor {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-3);
  }
  .pinned-page-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .pinned-page-tabs {
    display: flex;
    align-items: center;
    flex-wrap: nowrap;
    overflow-x: auto;
    scroll-padding-inline: var(--studio-space-1);
    gap: var(--studio-space-1);
    min-inline-size: 0;
    flex: 1 1 auto;
  }
  .pinned-page-tab {
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-3);
    border: var(--studio-grid-border-w) solid var(--studio-divider);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    font: inherit;
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    cursor: pointer;
    transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
  }
  .pinned-page-tab:hover {
    background: var(--studio-hover);
    color: var(--studio-text);
  }
  .pinned-page-tab.active,
  .pinned-page-tab[aria-selected="true"] {
    background: var(--studio-btn-tonal-bg);
    color: var(--studio-btn-tonal-text);
    border-color: var(--studio-primary);
  }
  .pinned-page-tab.drop-target {
    background: var(--studio-primary-tint);
    color: var(--studio-primary-text);
    border-style: dashed;
    border-color: var(--studio-primary);
  }
  .pinned-page-order-btns {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
    flex-shrink: 0;
  }
  .pinned-page-order-btns button {
    padding-inline: var(--studio-space-2);
  }
  :host(:dir(rtl)) .pinned-page-order-btns ha-icon {
    transform: scaleX(-1);
  }
  .pinned-page-bar-end {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    flex-shrink: 0;
  }
  .pinned-page-controls {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .pinned-page-title-field {
    flex: 1 1 auto;
    min-inline-size: 0;
  }
  .pinned-reflow-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .pinned-device-stage {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--studio-space-2);
    inline-size: 100%;
  }
  .pinned-device-screen {
    position: relative;
    inline-size: min(100%, var(--screen-frame-w));
    aspect-ratio: var(--screen-w) / var(--screen-h);
    border: var(--studio-grid-bezel-w) solid var(--studio-grid-bezel-border);
    border-radius: var(--screen-radius);
    background: var(--studio-grid-screen-bg);
    box-shadow: var(--studio-grid-bezel-shadow);
    overflow: hidden;
    user-select: none;
    container-type: inline-size;
  }
  .pinned-screen-chrome-header {
    position: absolute;
    inset-block-start: var(--screen-hdr-top);
    inset-inline: var(--grid-inset-x);
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--studio-space-1);
    pointer-events: none;
    z-index: 1;
  }
  .pinned-screen-title {
    max-inline-size: 100%;
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--studio-text-secondary);
    line-height: var(--studio-line-height-condensed);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pinned-screen-pips {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: var(--studio-space-1);
  }
  .pinned-screen-pip {
    inline-size: var(--studio-grid-pip-size);
    block-size: var(--studio-grid-pip-size);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-grid-pip-inactive);
  }
  .pinned-screen-pip.active {
    background: var(--studio-grid-pip-active);
  }
  .pinned-screen-home-bar {
    position: absolute;
    inset-block-end: var(--screen-home-bot);
    inset-inline: 0;
    margin-inline: auto;
    inline-size: var(--studio-grid-home-bar-w);
    block-size: var(--studio-grid-home-bar-h);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-text-disabled);
    opacity: 0.65;
    pointer-events: none;
    z-index: 1;
  }
  .pinned-screen-caption {
    font-size:var(--studio-font-caption);
    color: var(--studio-text-secondary);
    text-align: center;
  }
  .pinned-grid-canvas {
    position: absolute;
    inset-block-start: var(--grid-inset-top);
    inset-block-end: var(--grid-inset-bot);
    inset-inline: var(--grid-inset-x);
    display: grid;
    grid-template-columns: repeat(var(--grid-cols, 2), minmax(0, 1fr));
    grid-template-rows: repeat(var(--grid-rows, 3), minmax(0, 1fr));
    gap: var(--studio-grid-tile-gap);
    user-select: none;
  }
  .pinned-grid-slot-guide {
    grid-column: var(--grid-col) / span 1;
    grid-row: var(--grid-row) / span 1;
    border: var(--studio-grid-border-w) dashed var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: transparent;
    pointer-events: none;
    z-index: 1;
  }
  .pinned-grid-empty-cell {
    grid-column: var(--grid-col) / span 1;
    grid-row: var(--grid-row) / span 1;
    z-index: 2;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: 0;
    min-block-size: 0;
    padding: var(--studio-space-1);
    border: var(--studio-grid-border-w) dashed var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    cursor: pointer;
    transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease;
  }
  .pinned-grid-empty-cell:hover:not(:disabled) {
    border-color: var(--studio-primary);
    background: var(--studio-grid-empty-hover-bg);
    color: var(--studio-primary-text);
  }
  .pinned-grid-empty-cell:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
  .pinned-grid-tile {
    grid-column: var(--grid-col) / span var(--grid-w, 1);
    grid-row: var(--grid-row) / span var(--grid-h, 1);
    z-index: 3;
    position: relative;
    display: flex;
    flex-direction: column;
    justify-content: center;
    min-inline-size: 0;
    min-block-size: 0;
    padding: var(--studio-space-2);
    border: var(--studio-grid-border-w) solid var(--studio-badge-glass-border);
    border-radius: var(--studio-radius-control);
    background: var(--studio-surface);
    color: var(--studio-text);
    cursor: grab;
    touch-action: none;
    overflow: hidden;
    transition: border-color 0.15s ease, opacity 0.15s ease, background-color 0.15s ease;
  }
  .pinned-grid-tile:hover,
  .pinned-grid-tile:focus-visible {
    border-color: var(--studio-primary);
  }
  .pinned-grid-tile.is-selected {
    border-color: var(--studio-primary-text);
    box-shadow: var(--studio-tile-selected-shadow);
    z-index: 4;
  }
  .pinned-grid-tile.is-dragging {
    opacity: 0.65;
    cursor: grabbing;
    z-index: 5;
    transform: translate3d(var(--drag-x, 0px), var(--drag-y, 0px), 0);
    will-change: transform;
    transition: none;
  }
  .pinned-grid-tile.tile-accent-primary {
    border-color: var(--studio-badge-glass-primary-border);
  }
  .pinned-grid-tile.tile-accent-gold {
    border-color: var(--studio-badge-glass-gold-border);
  }
  .pinned-grid-tile.tile-accent-green {
    border-color: var(--studio-badge-glass-green-border);
  }
  .pinned-grid-tile.tile-accent-red {
    border-color: var(--studio-badge-glass-red-border);
  }
  .pinned-grid-tile.tile-accent-orange {
    border-color: var(--studio-badge-glass-orange-border);
  }
  .pinned-grid-tile.tile-accent-custom {
    background: color-mix(in srgb, var(--tile-custom-accent) 18%, var(--studio-surface));
    border-color: color-mix(in srgb, var(--tile-custom-accent) 45%, transparent);
  }
  .pinned-grid-tile.tile-accent-custom .pinned-tile-sub {
    color: var(--studio-text);
  }
  .pinned-grid-tile.tile-inverted {
    background: var(--studio-badge-inv-bg);
    color: var(--studio-badge-inv-fg);
    border-color: transparent;
  }
  .pinned-grid-tile.tile-inverted.tile-accent-primary {
    background: var(--studio-badge-inv-primary-bg);
    color: var(--studio-badge-inv-primary-fg);
  }
  .pinned-grid-tile.tile-inverted.tile-accent-gold {
    background: var(--studio-badge-inv-gold-bg);
    color: var(--studio-badge-inv-gold-fg);
  }
  .pinned-grid-tile.tile-inverted.tile-accent-green {
    background: var(--studio-badge-inv-green-bg);
    color: var(--studio-badge-inv-green-fg);
  }
  .pinned-grid-tile.tile-inverted.tile-accent-red {
    background: var(--studio-badge-inv-red-bg);
    color: var(--studio-badge-inv-red-fg);
  }
  .pinned-grid-tile.tile-inverted.tile-accent-orange {
    background: var(--studio-badge-inv-orange-bg);
    color: var(--studio-badge-inv-orange-fg);
  }
  .pinned-grid-tile.tile-inverted.tile-accent-custom {
    background: var(--tile-custom-accent);
    color: var(--tile-custom-accent-fg);
    border-color: transparent;
  }
  .pinned-grid-tile.tile-inverted.tile-accent-custom .pinned-tile-sub {
    color: inherit;
  }
  .pinned-tile-top-bar {
    position: absolute;
    inset-block-start: var(--studio-space-1);
    inset-inline: var(--studio-space-1);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-1);
    pointer-events: none;
  }
  .pinned-tile-meta-badges {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
  }
  .pinned-tile-span-badge {
    display: inline-flex;
    align-items: center;
    padding-block: 0;
    padding-inline: var(--studio-space-1);
    border-radius: var(--studio-radius-field);
    background: var(--studio-chip-primary-bg);
    color: var(--studio-chip-primary-text);
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height);
  }
  .pinned-tile-confirm-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: currentColor;
    opacity: 0.85;
  }
  .pinned-tile-actions {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
    pointer-events: auto;
    opacity: 0;
    transition: opacity 0.15s ease;
  }
  .pinned-grid-tile:hover .pinned-tile-actions,
  .pinned-grid-tile:focus-within .pinned-tile-actions,
  .pinned-grid-tile:focus-visible .pinned-tile-actions {
    opacity: 1;
  }
  @media (hover: none) {
    .pinned-tile-actions {
      opacity: 1;
    }
  }
  @media (pointer: coarse), (max-width: 640px) {
    .pinned-grid-tile .pinned-tile-actions,
    .pinned-grid-tile .pinned-tile-resize-handle {
      display: none;
    }
  }
  .pinned-selection-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    inline-size: 100%;
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    border: var(--studio-grid-border-w) solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-surface-alt);
    color: var(--studio-text);
  }
  .pinned-selection-summary {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
    min-inline-size: 0;
    flex: 1 1 var(--studio-field-width-compact);
    font-size:var(--studio-font-secondary);
    font-weight: var(--studio-weight-medium);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pinned-selection-actions {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .pinned-selection-toolbar button,
  .pinned-selection-toolbar select {
    min-block-size: var(--studio-control-height-compact);
  }
  @media (pointer: coarse) {
    .pinned-selection-toolbar button,
    .pinned-selection-toolbar select {
      min-inline-size: var(--studio-control-height);
      min-block-size: var(--studio-control-height);
    }
  }
  .pinned-tile-action-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    inline-size: var(--studio-grid-tile-action-size);
    block-size: var(--studio-grid-tile-action-size);
    padding: 0;
    border: var(--studio-grid-border-w) solid var(--studio-divider);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-surface);
    color: var(--studio-text);
    cursor: pointer;
  }
  .pinned-tile-action-btn:hover {
    background: var(--studio-btn-tonal-bg);
    color: var(--studio-btn-tonal-text);
    border-color: var(--studio-primary);
  }
  .pinned-tile-action-btn.danger:hover {
    background: var(--studio-danger-tonal-bg);
    color: var(--studio-danger-tonal-text);
    border-color: var(--studio-error);
  }
  .pinned-tile-content {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: var(--studio-space-1);
    text-align: center;
    min-inline-size: 0;
    padding-block-start: var(--studio-space-1);
  }
  .pinned-tile-text-stack {
    display: flex;
    flex-direction: column;
    min-inline-size: 0;
    gap: 0;
  }
  .pinned-grid-tile.tile-layout-wide .pinned-tile-content {
    flex-direction: row;
    justify-content: flex-start;
    text-align: start;
    gap: var(--studio-space-2);
    padding-inline: var(--studio-space-1);
    padding-block-start: 0;
  }
  .pinned-grid-tile.tile-layout-hero .shortcut-icon-badge {
    inline-size: var(--studio-grid-tile-badge-hero);
    block-size: var(--studio-grid-tile-badge-hero);
  }
  .pinned-grid-tile.tile-layout-hero .pinned-tile-label {
    font-size:var(--studio-font-body);
  }
  .pinned-tile-label {
    max-inline-size: 100%;
    font-size:var(--studio-font-secondary);
    font-weight: var(--studio-weight-medium);
    line-height: var(--studio-line-height-condensed);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pinned-tile-sub {
    max-inline-size: 100%;
    font-size:var(--studio-font-caption);
    color: var(--studio-text-secondary);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  @container (max-width: 340px) {
    .pinned-grid-tile {
      padding: var(--studio-space-1);
    }
    .pinned-grid-tile .shortcut-icon-badge {
      inline-size: var(--studio-grid-tile-badge-compact);
      block-size: var(--studio-grid-tile-badge-compact);
    }
    .pinned-grid-tile.tile-layout-hero .shortcut-icon-badge {
      inline-size: var(--studio-control-height-compact);
      block-size: var(--studio-control-height-compact);
    }
    .pinned-tile-label {
      font-size:var(--studio-font-caption);
    }
  }
  .pinned-grid-tile.tile-inverted .pinned-tile-sub {
    color: inherit;
  }
  .pinned-tile-resize-handle {
    position: absolute;
    inset-block-end: 0;
    inset-inline-end: 0;
    display: inline-flex;
    align-items: flex-end;
    justify-content: flex-end;
    inline-size: var(--studio-grid-resize-size);
    block-size: var(--studio-grid-resize-size);
    padding: var(--studio-space-1);
    border: none;
    border-radius: var(--studio-radius-field);
    background: transparent;
    color: currentColor;
    cursor: nwse-resize;
    touch-action: none;
    opacity: 0.55;
    transition: opacity 0.15s ease;
  }
  .pinned-tile-resize-handle::after {
    content: "";
    inline-size: var(--studio-grid-resize-grip);
    block-size: var(--studio-grid-resize-grip);
    border-inline-end: var(--studio-grid-border-strong-w) solid currentColor;
    border-block-end: var(--studio-grid-border-strong-w) solid currentColor;
    border-end-end-radius: var(--studio-radius-field);
  }
  :host(:dir(rtl)) .pinned-tile-resize-handle {
    cursor: nesw-resize;
  }
  .pinned-grid-tile:hover .pinned-tile-resize-handle,
  .pinned-grid-tile:focus-within .pinned-tile-resize-handle,
  .pinned-tile-resize-handle:focus-visible {
    opacity: 1;
  }
  .pinned-grid-ghost {
    grid-column: var(--grid-col) / span var(--grid-w, 1);
    grid-row: var(--grid-row) / span var(--grid-h, 1);
    z-index: 4;
    border-radius: var(--studio-radius-control);
    pointer-events: none;
  }
  .pinned-grid-ghost.valid {
    border: var(--studio-grid-border-strong-w) dashed var(--studio-grid-ghost-valid-border);
    background: var(--studio-grid-ghost-valid-bg);
  }
  .pinned-grid-ghost.invalid {
    border: var(--studio-grid-border-strong-w) dashed var(--studio-grid-ghost-invalid-border);
    background: var(--studio-grid-ghost-invalid-bg);
  }
  .pinned-copy-bar {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    padding-block-start: var(--studio-space-2);
    border-block-start: var(--studio-grid-border-w) solid var(--studio-divider);
  }
  .pinned-copy-label {
    font-size:var(--studio-font-secondary);
    font-weight: var(--studio-weight-medium);
    color: var(--studio-text-secondary);
  }
  .pinned-copy-bar select {
    flex: 1 1 auto;
    min-inline-size: var(--studio-field-width-compact);
  }
  .pinned-grid-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .pinned-grid-count {
    font-size:var(--studio-font-secondary);
    color: var(--studio-text-secondary);
  }

  /* Shortcut Modal Tile Layout Section (D-086) */
  .shortcut-tile-layout {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding-block-start: var(--studio-space-2);
    border-block-start: var(--studio-grid-border-w) solid var(--studio-divider);
  }
  .shortcut-tile-layout-row {
    display: flex;
    align-items: flex-start;
    flex-wrap: wrap;
    gap: var(--studio-space-4);
  }
  .shortcut-span-field {
    flex: 0 0 auto;
  }
  .shortcut-span-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-2);
  }
  .shortcut-page-field {
    flex: 1 1 auto;
    min-inline-size: 0;
  }
  .span-matrix {
    display: grid;
    grid-template-columns: repeat(var(--grid-cols, 2), var(--studio-span-cell-size));
    grid-template-rows: repeat(var(--grid-rows, 3), var(--studio-span-cell-size));
    gap: var(--studio-space-1);
    padding: var(--studio-space-1);
    border: var(--studio-grid-border-w) solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    inline-size: max-content;
  }
  .span-matrix-cell {
    inline-size: var(--studio-span-cell-size);
    block-size: var(--studio-span-cell-size);
    padding: 0;
    border: var(--studio-grid-border-w) solid var(--studio-divider);
    border-radius: var(--studio-span-cell-radius);
    background: var(--studio-surface);
    cursor: pointer;
    transition: background-color 0.12s ease, border-color 0.12s ease;
  }
  .span-matrix-cell.hovered,
  .span-matrix-cell.is-preview,
  .span-cell.is-preview {
    background: var(--studio-primary-tint);
    border-color: var(--studio-primary);
  }
  .span-matrix-cell.selected {
    background: var(--studio-btn-tonal-bg);
    border-color: var(--studio-primary);
  }
  .span-matrix-cell.would-reflow {
    border-style: dashed;
    border-color: var(--studio-warning);
  }
`;var zs=B`
  .skip-link {
    position: fixed;
    inset-block-start: -100px;
    inset-inline-start: var(--studio-space-3);
    z-index: 60;
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-4);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-btn-accent-bg);
    color: var(--studio-btn-accent-text);
    font-weight: var(--studio-weight-medium);
    text-decoration: none;
    box-shadow: var(--studio-overlay-shadow);
  }
  .skip-link:focus-visible {
    inset-block-start: var(--studio-space-2);
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }

  header.latter-top-titlebar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-3);
    min-block-size: var(--studio-header-height);
    padding-block: var(--studio-space-1);
    padding-inline: var(--studio-space-3);
    background: var(--studio-header-bg);
    color: var(--studio-header-text);
    border-block-end: var(--studio-header-border);
    position: sticky;
    inset-block-start: 0;
    z-index: 30;
  }
  .titlebar-brand {
    display: flex;
    align-items: center;
    gap: var(--studio-space-3);
    font-size:var(--studio-font-title);
    font-weight: var(--studio-weight-regular);
    user-select: none;
  }
  .titlebar-brand .ha-menu-btn { color: var(--studio-header-icon); display: none; }
  :host([show-menu]) .titlebar-brand .ha-menu-btn { display: inline-flex; }
  .titlebar-title { padding-inline-start: var(--studio-space-3); }
  :host([show-menu]) .titlebar-title { padding-inline-start: 0; }
  .titlebar-actions {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
  }

  .app-shell {
    display: grid;
    grid-template-columns: var(--studio-sidebar-width) minmax(0, 1fr);
    min-block-size: calc(100dvh - var(--studio-header-height) - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
  }
  aside.sidebar {
    min-inline-size: 0;
    background: var(--studio-sidebar-bg);
    border-inline-end: 1px solid var(--studio-divider);
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-4);
    padding-inline: var(--studio-space-3);
    position: sticky;
    inset-block-start: var(--studio-header-height);
    block-size: calc(100dvh - var(--studio-header-height) - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
    overflow-y: auto;
    scrollbar-gutter: stable;
  }
  .scope-tabs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--studio-space-1);
    padding: var(--studio-space-1);
    background: var(--studio-input-bg);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
  }
  .scope-tab {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-block-size: var(--studio-control-height-compact);
    border: none;
    border-radius: var(--studio-radius-control);
    background: transparent;
    color: var(--studio-text-secondary);
    font: inherit;
    font-weight: var(--studio-weight-medium);
    text-decoration: none;
    cursor: pointer;
  }
  .scope-tab.active {
    background: var(--studio-btn-tonal-bg);
    color: var(--studio-btn-tonal-text);
  }
  .nav-list {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
  }
  .nav-btn {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-2);
    inline-size: 100%;
    min-block-size: var(--studio-control-height);
    padding-block: 0;
    padding-inline: var(--studio-space-3);
    border: none;
    border-radius: var(--studio-radius-control);
    background: transparent;
    color: var(--studio-text);
    font: inherit;
    font-weight: var(--studio-weight-medium);
    text-align: start;
    text-decoration: none;
    white-space: nowrap;
    cursor: pointer;
  }
  .nav-btn:hover { background: var(--studio-hover); }
  .nav-btn.active {
    background: var(--studio-nav-active-bg);
    color: var(--studio-nav-active-text);
  }
  .nav-device-context {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: var(--studio-space-2);
    padding-block-end: var(--studio-space-3);
    margin-block-end: var(--studio-space-2);
    border-block-end: 1px solid var(--studio-divider);
  }
  .nav-back-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    inline-size: var(--studio-control-height-compact);
    block-size: var(--studio-control-height-compact);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    text-decoration: none;
    cursor: pointer;
  }
  .nav-back-btn:hover {
    background: var(--studio-hover);
    color: var(--studio-text);
  }
  .nav-back-btn:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset-tight);
    border-color: var(--studio-primary-text);
  }
  .nav-back-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    --mdc-icon-size: var(--studio-icon-size-lg);
  }
  :host(:dir(rtl)) .nav-back-icon {
    transform: scaleX(-1);
  }
  .nav-device-title {
    flex: 1 1 auto;
    min-inline-size: 0;
    padding-block: var(--studio-space-1);
    padding-inline: var(--studio-space-1);
    font-size:var(--studio-font-section);
    font-weight: var(--studio-weight-medium);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .nav-device-switcher {
    flex: 1 1 auto;
    min-inline-size: 0;
    min-block-size: var(--studio-control-height-compact);
    padding-block: var(--studio-space-1);
    padding-inline: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: var(--studio-text);
    font: inherit;
    font-size:var(--studio-input-font-size);
    font-weight: var(--studio-weight-medium);
    cursor: pointer;
  }
  .nav-device-switcher:hover {
    background: var(--studio-hover);
  }
  .nav-device-switcher:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset-tight);
    border-color: var(--studio-primary-text);
    box-shadow: none;
  }
  .nav-badge {
    min-inline-size: 20px;
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    text-align: center;
    font-variant-numeric: tabular-nums;
  }
  .main-area { min-inline-size: 0; }
  .content-wrap {
    max-inline-size: var(--studio-content-max-width);
    margin-block: 0;
    margin-inline: auto;
    padding: var(--studio-space-5);
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-4);
    container-type: inline-size;
    container-name: studio-content;
  }
  .content-wrap > section {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-4);
    min-inline-size: 0;
  }
  .page-title {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    font-size:var(--studio-font-title);
    font-weight: var(--studio-weight-regular);
    text-wrap: balance;
  }
  .page-subtitle {
    color: var(--studio-text-secondary);
    font-weight: var(--studio-weight-regular);
  }
  .is-loading .content-wrap > section { display: none !important; }
  .columns {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--studio-space-4);
    align-items: start;
  }
  .column {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-4);
    min-inline-size: 0;
  }
  @container studio-content (max-width: 760px) {
    .columns { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 860px) {
    .titlebar-brand .ha-menu-btn { display: inline-flex; }
    .titlebar-title { padding-inline-start: 0; }
    .app-shell { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto 1fr; }
    aside.sidebar {
      align-self: start;
      position: static;
      inset-block-start: auto;
      block-size: auto;
      padding-block: var(--studio-space-2);
      padding-inline: var(--studio-space-3);
      border-inline-end: none;
      border-block-end: 1px solid var(--studio-divider);
    }
    .nav-device-context {
      display: inline-flex;
      flex-direction: row;
      align-items: center;
      gap: var(--studio-space-1);
      flex-shrink: 0;
      padding-block-end: 0;
      margin-block-end: 0;
      padding-inline-end: var(--studio-space-2);
      margin-inline-end: var(--studio-space-1);
      border-block-end: none;
      border-inline-end: 1px solid var(--studio-divider);
    }
    .nav-back-btn {
      border-radius: var(--studio-radius-pill);
    }
    .nav-device-title { display: none; }
    .nav-device-switcher {
      flex: 0 1 auto;
      inline-size: auto;
      max-inline-size: var(--studio-field-width-compact);
      flex-shrink: 0;
      border-radius: var(--studio-radius-pill);
    }
    .nav-list {
      flex-direction: row;
      overflow-x: auto;
      mask-image: var(--studio-nav-scroll-mask);
      scroll-padding-inline: var(--studio-space-2);
      padding-block: var(--studio-space-1);
      padding-inline: var(--studio-space-1);
    }
    .nav-btn {
      inline-size: auto;
      border: 1px solid var(--studio-divider);
      border-radius: var(--studio-radius-pill);
    }
    .content-wrap {
      padding-block: var(--studio-space-4) var(--studio-space-5);
      padding-inline: var(--studio-space-3);
    }
    :host {
      scroll-padding-block-start: calc(var(--studio-header-height) + var(--studio-space-4));
    }
  }
  @media (max-height: 500px) {
    header.latter-top-titlebar {
      position: static;
      inset-block-start: auto;
    }
    aside.sidebar {
      position: static;
      inset-block-start: auto;
      block-size: auto;
    }
    :host {
      scroll-padding-block-start: var(--studio-space-4);
    }
  }
`;var Da=B`
  :host {
    /* Typography & spacing scale */
    --studio-font-family: var(--ha-font-family-body, inherit);
    --studio-font-code: var(--ha-font-family-code, monospace);
    --studio-font-title: var(--ha-font-size-xl, 20px);
    --studio-font-section: var(--ha-font-size-l, 16px);
    --studio-font-body: var(--ha-font-size-m, 14px);
    --studio-font-secondary: var(--ha-font-size-s, 12px);
    --studio-font-caption: var(--ha-font-size-s, 12px);
    --studio-input-font-size: inherit;
    --studio-weight-regular: var(--ha-font-weight-normal, 400);
    --studio-weight-medium: var(--ha-font-weight-medium, 500);
    --studio-line-height: var(--ha-line-height-normal, 1.6);
    --studio-line-height-condensed: var(--ha-line-height-condensed, 1.2);
    --studio-font-card-title: var(--ha-card-header-font-size, var(--ha-font-size-2xl, 24px));
    --studio-card-title-tracking: -0.012em;
    --studio-space-1: var(--ha-space-1, 4px);
    --studio-space-2: var(--ha-space-2, 8px);
    --studio-space-3: var(--ha-space-3, 12px);
    --studio-space-4: var(--ha-space-4, 16px);
    --studio-space-card-top: var(--ha-space-5, 20px);
    --studio-space-5: var(--ha-space-6, 24px);

    /* Radii & geometry */
    --studio-radius-card: var(--ha-card-border-radius, var(--ha-border-radius-lg, 12px));
    --studio-radius-control: var(--ha-border-radius-md, 8px);
    --studio-radius-field: var(--ha-border-radius-sm, 4px);
    --studio-radius-button: var(--ha-button-border-radius, var(--ha-border-radius-pill, 9999px));
    --studio-radius-dialog: var(--ha-dialog-border-radius, var(--ha-border-radius-3xl, 24px));
    --studio-radius-pill: var(--ha-border-radius-pill, 9999px);
    --studio-card-border-width: var(--ha-card-border-width, 1px);
    --studio-control-height: var(--ha-button-height, 40px);
    --studio-control-height-compact: 32px;
    --studio-row-min-height: 56px;
    --studio-header-height: var(--header-height, 56px);
    --studio-sidebar-width: 244px;

    /* Surfaces & borders */
    --studio-bg: var(--primary-background-color, #fafafa);
    --studio-surface: var(--ha-card-background, var(--card-background-color, #ffffff));
    --studio-surface-alt: var(--secondary-background-color, #f0f0f0);
    --studio-header-bg: var(--app-header-background-color, var(--sidebar-background-color, #ffffff));
    --studio-header-text: var(--app-header-text-color, var(--primary-text-color, #212121));
    --studio-header-icon: var(--sidebar-icon-color, var(--secondary-text-color, #616161));
    --studio-header-border: var(--app-header-border-bottom, 1px solid var(--divider-color, rgba(0, 0, 0, 0.12)));
    --studio-sidebar-bg: var(--sidebar-background-color, var(--card-background-color, #ffffff));
    --studio-input-bg: var(--input-fill-color, rgba(0, 0, 0, 0.04));
    --studio-field-bg: var(--ha-color-form-background, var(--input-fill-color, #f5f5f5));
    --studio-field-bg-hover: var(--ha-color-form-background-hover, var(--studio-field-bg));
    --studio-field-line: var(--ha-color-border-neutral-loud, var(--input-idle-line-color, rgba(0, 0, 0, 0.42)));
    --studio-popup-bg: var(--card-background-color, #ffffff);
    --studio-divider: var(--divider-color, rgba(0, 0, 0, 0.12));
    --studio-card-border: var(--ha-card-border-color, var(--divider-color, rgba(0, 0, 0, 0.12)));
    --studio-text: var(--primary-text-color, #212121);
    --studio-text-secondary: color-mix(in srgb, var(--secondary-text-color, #5f6368) 78%, var(--primary-text-color, #212121));
    --studio-text-disabled: var(--disabled-text-color, #9e9e9e);
    --studio-primary: var(--primary-color, #007299);
    --studio-primary-text: var(--ha-color-on-primary-normal, color-mix(in srgb, var(--primary-color, #007299) 58%, var(--primary-text-color, #212121)));
    --studio-primary-tint: rgba(var(--rgb-primary-color, 0, 154, 199), 0.12);
    --studio-hover: rgba(var(--rgb-primary-text-color, 33, 33, 33), 0.06);

    /* WCAG 2.2 AA (>= 4.5:1) tonal fill/text pairs for buttons, active nav, & semantic chips */
    --studio-btn-accent-bg: var(--ha-color-fill-primary-loud-resting, #007299);
    --studio-btn-accent-bg-hover: var(--ha-color-fill-primary-loud-hover, var(--studio-btn-accent-bg));
    --studio-btn-accent-text: var(--ha-color-on-primary-loud, var(--text-primary-color, #ffffff));
    --studio-btn-tonal-bg: var(--ha-color-fill-primary-normal-resting, #d8eff7);
    --studio-btn-tonal-bg-hover: var(--ha-color-fill-primary-normal-hover, #c2e6f2);
    --studio-btn-tonal-text: var(--ha-color-on-primary-normal, #005b78);
    --studio-btn-plain-hover: var(--ha-color-fill-primary-quiet-resting, var(--studio-primary-tint));
    --studio-nav-active-bg: var(--ha-color-fill-primary-normal-resting, #d8eff7);
    --studio-nav-active-text: var(--ha-color-on-primary-normal, #005b78);

    --studio-chip-primary-bg: var(--ha-color-fill-primary-normal-resting, #d8eff7);
    --studio-chip-primary-text: var(--ha-color-on-primary-normal, #005b78);
    --studio-chip-success-bg: var(--ha-color-fill-success-normal-resting, #dcf2df);
    --studio-chip-success-text: var(--ha-color-on-success-normal, #1b5e20);
    --studio-chip-warning-bg: var(--ha-color-fill-warning-normal-resting, #fff0d1);
    --studio-chip-warning-text: var(--ha-color-on-warning-normal, #7a4900);
    --studio-chip-danger-bg: var(--ha-color-fill-danger-normal-resting, #fbe4e2);
    --studio-chip-danger-text: var(--ha-color-on-danger-normal, #9e1c13);

    --studio-danger-tonal-bg: var(--ha-color-fill-danger-normal-resting, #fbe4e2);
    --studio-danger-tonal-bg-hover: var(--ha-color-fill-danger-normal-hover, #f5cbc7);
    --studio-danger-tonal-text: var(--ha-color-on-danger-normal, #9e1c13);
    --studio-danger-loud-bg: var(--ha-color-fill-danger-loud-resting, #c62828);
    --studio-danger-loud-bg-hover: var(--ha-color-fill-danger-loud-hover, #ad1f1f);
    --studio-danger-loud-text: var(--ha-color-on-danger-loud, #ffffff);

    /* Per-shortcut badge style & semantic accent tokens (WCAG 2.2 AA >= 4.5:1) */
    --studio-swatch-dot-size: 12px;
    --studio-badge-glass-bg: #e8ecf0;
    --studio-badge-glass-fg: #212121;
    --studio-badge-glass-border: rgba(0, 0, 0, 0.14);
    --studio-badge-glass-primary-bg: var(--ha-color-fill-primary-normal-resting, #d8eff7);
    --studio-badge-glass-primary-fg: var(--ha-color-on-primary-normal, #005b78);
    --studio-badge-glass-primary-border: rgba(0, 114, 153, 0.28);
    --studio-badge-glass-gold-bg: #fef3c7;
    --studio-badge-glass-gold-fg: #78350f;
    --studio-badge-glass-gold-border: rgba(217, 119, 6, 0.32);
    --studio-badge-glass-green-bg: #dcfce7;
    --studio-badge-glass-green-fg: #14532d;
    --studio-badge-glass-green-border: rgba(22, 163, 74, 0.3);
    --studio-badge-glass-red-bg: #fee2e2;
    --studio-badge-glass-red-fg: #991b1b;
    --studio-badge-glass-red-border: rgba(220, 38, 38, 0.3);
    --studio-badge-glass-orange-bg: #ffedd5;
    --studio-badge-glass-orange-fg: #9a3412;
    --studio-badge-glass-orange-border: rgba(234, 88, 12, 0.32);

    --studio-badge-inv-bg: #1f2937;
    --studio-badge-inv-fg: #ffffff;
    --studio-badge-inv-primary-bg: var(--ha-color-fill-primary-loud-resting, #007299);
    --studio-badge-inv-primary-fg: var(--ha-color-on-primary-loud, #ffffff);
    --studio-badge-inv-gold-bg: #f59e0b;
    --studio-badge-inv-gold-fg: #1c1917;
    --studio-badge-inv-green-bg: #15803d;
    --studio-badge-inv-green-fg: #ffffff;
    --studio-badge-inv-red-bg: #c62828;
    --studio-badge-inv-red-fg: #ffffff;
    --studio-badge-inv-orange-bg: #c2410c;
    --studio-badge-inv-orange-fg: #ffffff;

    --studio-accent-dot-primary: var(--primary-color, #007299);
    --studio-accent-dot-gold: #d97706;
    --studio-accent-dot-green: #16a34a;
    --studio-accent-dot-red: #dc2626;
    --studio-accent-dot-orange: #ea580c;

    /* Switch, status, shadows, & scroll masks */
    --studio-switch-track: var(--ha-switch-background-color, var(--ha-color-fill-disabled-quiet-resting, #e0e0e0));
    --studio-switch-border: var(--ha-switch-border-color, var(--ha-color-border-neutral-normal, #7a7a7a));
    --studio-switch-thumb: var(--ha-switch-thumb-background-color, var(--ha-color-on-neutral-normal, #616161));
    --studio-switch-on-track: var(--ha-switch-checked-background-color, var(--ha-color-fill-primary-normal-resting, #d8eff7));
    --studio-switch-on-border: var(--ha-switch-checked-border-color, var(--ha-color-border-primary-loud, var(--primary-color, #009ac7)));
    --studio-switch-on-thumb: var(--ha-switch-checked-thumb-background-color, var(--ha-color-on-primary-normal, #005b78));
    --studio-switch-thumb-shadow: var(--ha-switch-thumb-box-shadow, var(--ha-box-shadow-s, 0 1px 2px rgba(0, 0, 0, 0.3)));
    --studio-toast-bg: var(--primary-text-color, #212121);
    --studio-toast-text: var(--card-background-color, #ffffff);
    --studio-toast-btn-hover: rgba(255, 255, 255, 0.16);
    --studio-toast-error-btn-hover: rgba(255, 255, 255, 0.14);
    --studio-scrollbar-thumb: var(--scrollbar-thumb-color, rgb(140, 140, 140));
    --studio-success: var(--success-color, #2e7d32);
    --studio-warning: var(--warning-color, #ef6c00);
    --studio-error: var(--error-color, #c62828);
    --studio-error-text: var(--ha-color-on-danger-normal, #9e1c13);
    --studio-info: var(--info-color, #0277bd);
    --studio-focus-ring-width: 2px;
    --studio-focus-ring-offset: 2px;
    --studio-focus-ring-offset-tight: 1px;
    --studio-focus-underline-shadow: inset 0 -1px 0 var(--studio-primary-text);
    --studio-error-underline-shadow: inset 0 -1px 0 var(--studio-error-text);
    --studio-tile-selected-shadow: 0 0 0 2px var(--studio-surface), 0 0 0 4px var(--studio-primary-text);
    --studio-warning-tint: color-mix(in srgb, var(--studio-warning) 14%, transparent);
    --studio-error-tint: color-mix(in srgb, var(--studio-error) 14%, transparent);
    --studio-info-tint: color-mix(in srgb, var(--studio-info) 14%, transparent);
    --studio-card-shadow: var(--ha-card-box-shadow, none);
    --studio-handoff-surface: color-mix(in srgb, var(--studio-primary) 8%, var(--studio-surface));
    --studio-handoff-ring: inset 0 0 0 1px var(--studio-primary);
    --studio-card-handoff-shadow: inset 0 0 0 1px var(--studio-primary), var(--studio-card-shadow);
    --studio-overlay-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    --studio-scrim: rgba(0, 0, 0, 0.5);
    --studio-media-bg: var(--secondary-background-color, #000000);
    --studio-photo-badge-bg: rgba(0, 0, 0, 0.68);
    --studio-photo-badge-text: #ffffff;
    --studio-photo-ring-selected: 0 0 0 2px var(--studio-primary);
    --studio-dropzone-bg: color-mix(in srgb, var(--studio-primary) 6%, var(--studio-input-bg));
    /* Visual tile-grid page editor tokens (D-086) */
    --studio-grid-dialog-width: min(740px, calc(100vw - 32px));
    --studio-grid-bezel-w: 6px;
    --studio-grid-bezel-flat-radius: 6px;
    --studio-grid-bezel-border: #2b3038;
    --studio-grid-bezel-shadow: 0 4px 16px rgba(0, 0, 0, 0.14);
    --studio-grid-screen-bg: var(--studio-surface-alt);
    --studio-grid-home-bar-w: 56px;
    --studio-grid-home-bar-h: 4px;
    --studio-grid-pip-size: 5px;
    --studio-grid-pip-active: var(--studio-primary);
    --studio-grid-pip-inactive: var(--studio-divider);
    --studio-grid-tile-gap: 6px;
    --studio-grid-tile-badge-hero: 40px;
    --studio-grid-tile-badge-compact: 26px;
    --studio-grid-tile-action-size: 32px;
    --studio-grid-resize-size: 32px;
    --studio-grid-resize-grip: 10px;
    --studio-grid-border-w: 1px;
    --studio-grid-border-strong-w: 2px;
    --studio-grid-ghost-valid-bg: color-mix(in srgb, var(--studio-primary) 18%, transparent);
    --studio-grid-ghost-valid-border: var(--studio-primary);
    --studio-grid-ghost-invalid-bg: color-mix(in srgb, var(--studio-error) 18%, transparent);
    --studio-grid-ghost-invalid-border: var(--studio-error);
    --studio-grid-empty-hover-bg: color-mix(in srgb, var(--studio-primary) 8%, var(--studio-input-bg));
    --studio-span-cell-size: 32px;
    --studio-span-cell-radius: 6px;
    --studio-icon-size-sm: 14px;
    --studio-icon-size-md: 16px;
    --studio-icon-size-lg: 18px;
    --studio-icon-size-xl: 20px;
    --studio-chip-min-height: 22px;
    --studio-combobox-max-h: 280px;
    --studio-field-width: 260px;
    --studio-field-width-compact: 140px;
    --studio-range-width: 140px;
    --studio-lux-input-width: 76px;
    --studio-content-max-width: 1140px;
    --studio-log-max-height: 380px;
    --studio-cam-preview-max-w: 360px;
    --studio-photo-pool-thumb-size: 48px;
    --studio-photo-picker-thumb-size: 88px;
    --studio-filmstrip-thumb-size: 56px;
    --studio-media-scroll-max-h: 360px;
    --studio-photo-picker-max-h: 320px;
    --studio-mdi-grid-max-h: 168px;
    --studio-color-hex-width: 120px;
    --studio-nav-scroll-mask-dir: to right;
    --studio-nav-scroll-mask: linear-gradient(
      var(--studio-nav-scroll-mask-dir),
      transparent 0,
      #000000 12px,
      #000000 calc(100% - 16px),
      transparent 100%
    );

    display: block;
    min-block-size: calc(100dvh - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
    background: var(--studio-bg);
    color: var(--studio-text);
    font-family: var(--studio-font-family);
    font-size:var(--studio-font-body);
    font-weight: var(--studio-weight-regular);
    line-height: var(--studio-line-height);
    -webkit-tap-highlight-color: transparent;
    color-scheme: light;
    scrollbar-color: var(--studio-scrollbar-thumb) transparent;
    scroll-padding-block-start: calc(var(--studio-header-height) + var(--studio-space-4));
  }
  :host([hidden]) { display: none; }

  :host([dark]) {
    --studio-bg: var(--primary-background-color, #111111);
    --studio-surface: var(--ha-card-background, var(--card-background-color, #1c1c1c));
    --studio-surface-alt: var(--secondary-background-color, #282828);
    --studio-header-bg: var(--app-header-background-color, var(--sidebar-background-color, #1c1c1c));
    --studio-header-text: var(--app-header-text-color, var(--primary-text-color, #e1e1e1));
    --studio-header-icon: var(--sidebar-icon-color, var(--secondary-text-color, #9b9b9b));
    --studio-header-border: var(--app-header-border-bottom, 1px solid var(--divider-color, rgba(225, 225, 225, 0.12)));
    --studio-sidebar-bg: var(--sidebar-background-color, var(--card-background-color, #1c1c1c));
    --studio-input-bg: var(--input-fill-color, rgba(255, 255, 255, 0.05));
    --studio-field-bg: var(--ha-color-form-background, var(--input-fill-color, #363636));
    --studio-field-line: var(--ha-color-border-neutral-loud, var(--input-idle-line-color, rgba(255, 255, 255, 0.42)));
    --studio-popup-bg: var(--card-background-color, #1c1c1c);
    --studio-divider: var(--divider-color, rgba(225, 225, 225, 0.12));
    --studio-card-border: var(--ha-card-border-color, var(--divider-color, rgba(225, 225, 225, 0.12)));
    --studio-text: var(--primary-text-color, #e1e1e1);
    --studio-text-secondary: var(--secondary-text-color, #a8a8a8);
    --studio-text-disabled: var(--disabled-text-color, #6f6f6f);
    --studio-primary: var(--primary-color, #38bdf8);
    --studio-primary-text: var(--ha-color-on-primary-normal, color-mix(in srgb, var(--primary-color, #4fc3f7) 85%, #ffffff));
    --studio-primary-tint: rgba(var(--rgb-primary-color, 56, 189, 248), 0.12);
    --studio-hover: rgba(var(--rgb-primary-text-color, 225, 225, 225), 0.06);

    --studio-btn-accent-bg: var(--ha-color-fill-primary-loud-resting, #006a8e);
    --studio-btn-accent-bg-hover: var(--ha-color-fill-primary-loud-hover, #007da3);
    --studio-btn-accent-text: var(--ha-color-on-primary-loud, #ffffff);
    --studio-btn-tonal-bg: var(--ha-color-fill-primary-normal-resting, #0b3545);
    --studio-btn-tonal-bg-hover: var(--ha-color-fill-primary-normal-hover, #104559);
    --studio-btn-tonal-text: var(--ha-color-on-primary-normal, #7bd6f5);
    --studio-nav-active-bg: var(--ha-color-fill-primary-normal-resting, #0b3545);
    --studio-nav-active-text: var(--ha-color-on-primary-normal, #7bd6f5);

    --studio-chip-primary-bg: var(--ha-color-fill-primary-normal-resting, #0b3545);
    --studio-chip-primary-text: var(--ha-color-on-primary-normal, #7bd6f5);
    --studio-chip-success-bg: var(--ha-color-fill-success-normal-resting, #143619);
    --studio-chip-success-text: var(--ha-color-on-success-normal, #81e287);
    --studio-chip-warning-bg: var(--ha-color-fill-warning-normal-resting, #3b2a07);
    --studio-chip-warning-text: var(--ha-color-on-warning-normal, #ffd166);
    --studio-chip-danger-bg: var(--ha-color-fill-danger-normal-resting, #3d1614);
    --studio-chip-danger-text: var(--ha-color-on-danger-normal, #ff9b93);

    --studio-danger-tonal-bg: var(--ha-color-fill-danger-normal-resting, #3d1614);
    --studio-danger-tonal-bg-hover: var(--ha-color-fill-danger-normal-hover, #4f1d1a);
    --studio-danger-tonal-text: var(--ha-color-on-danger-normal, #ff9b93);
    --studio-danger-loud-bg: var(--ha-color-fill-danger-loud-resting, #c62828);
    --studio-danger-loud-bg-hover: var(--ha-color-fill-danger-loud-hover, #d32f2f);
    --studio-danger-loud-text: var(--ha-color-on-danger-loud, #ffffff);

    --studio-badge-glass-bg: #2c3138;
    --studio-badge-glass-fg: #f1f5f9;
    --studio-badge-glass-border: rgba(255, 255, 255, 0.16);
    --studio-badge-glass-primary-bg: var(--ha-color-fill-primary-normal-resting, #0b3545);
    --studio-badge-glass-primary-fg: var(--ha-color-on-primary-normal, #7bd6f5);
    --studio-badge-glass-primary-border: rgba(56, 189, 248, 0.34);
    --studio-badge-glass-gold-bg: #3d2b08;
    --studio-badge-glass-gold-fg: #fcd34d;
    --studio-badge-glass-gold-border: rgba(251, 191, 36, 0.34);
    --studio-badge-glass-green-bg: #10331e;
    --studio-badge-glass-green-fg: #6ee7b7;
    --studio-badge-glass-green-border: rgba(74, 222, 128, 0.32);
    --studio-badge-glass-red-bg: #3f1515;
    --studio-badge-glass-red-fg: #fca5a5;
    --studio-badge-glass-red-border: rgba(248, 113, 113, 0.34);
    --studio-badge-glass-orange-bg: #411e09;
    --studio-badge-glass-orange-fg: #fdba74;
    --studio-badge-glass-orange-border: rgba(251, 146, 60, 0.34);

    --studio-badge-inv-bg: #f1f5f9;
    --studio-badge-inv-fg: #111827;
    --studio-badge-inv-primary-bg: #38bdf8;
    --studio-badge-inv-primary-fg: #082f49;
    --studio-badge-inv-gold-bg: #fbbf24;
    --studio-badge-inv-gold-fg: #1c1917;
    --studio-badge-inv-green-bg: #4ade80;
    --studio-badge-inv-green-fg: #052e16;
    --studio-badge-inv-red-bg: #f87171;
    --studio-badge-inv-red-fg: #450a0a;
    --studio-badge-inv-orange-bg: #fb923c;
    --studio-badge-inv-orange-fg: #431407;

    --studio-accent-dot-primary: var(--primary-color, #38bdf8);
    --studio-accent-dot-gold: #fbbf24;
    --studio-accent-dot-green: #4ade80;
    --studio-accent-dot-red: #f87171;
    --studio-accent-dot-orange: #fb923c;
    --studio-grid-bezel-border: #464e59;
    --studio-grid-bezel-shadow: 0 6px 20px rgba(0, 0, 0, 0.4);

    --studio-switch-track: var(--ha-switch-background-color, var(--ha-color-fill-disabled-quiet-resting, #202020));
    --studio-switch-border: var(--ha-switch-border-color, var(--ha-color-border-neutral-normal, #7a7a7a));
    --studio-switch-thumb: var(--ha-switch-thumb-background-color, var(--ha-color-on-neutral-normal, #989898));
    --studio-switch-on-track: var(--ha-switch-checked-background-color, var(--ha-color-fill-primary-normal-resting, #0b3545));
    --studio-switch-on-border: var(--ha-switch-checked-border-color, var(--ha-color-border-primary-loud, var(--primary-color, #009ac7)));
    --studio-switch-on-thumb: var(--ha-switch-checked-thumb-background-color, var(--ha-color-on-primary-normal, #7bd6f5));
    --studio-toast-bg: var(--primary-text-color, #e1e1e1);
    --studio-toast-text: var(--card-background-color, #1c1c1c);
    --studio-toast-btn-hover: rgba(0, 0, 0, 0.12);
    --studio-scrollbar-thumb: var(--scrollbar-thumb-color, rgb(110, 110, 110));
    --studio-success: var(--success-color, #43a047);
    --studio-warning: var(--warning-color, #ffa600);
    --studio-error: var(--error-color, #db4437);
    --studio-error-text: var(--ha-color-on-danger-normal, #ff8a80);
    --studio-info: var(--info-color, #039be5);
    color-scheme: dark;
  }
  :host(:dir(rtl)) {
    --studio-nav-scroll-mask-dir: to left;
  }

  * { box-sizing: border-box; }
  .hidden { display: none !important; }
  .studio-root {
    min-block-size: calc(100dvh - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
    display: flex;
    flex-direction: column;
    background: var(--studio-bg);
  }
  h1, h2, h3, h4, p { margin: 0; }
  code, .mono {
    font-family: var(--studio-font-code);
    font-size:var(--studio-font-secondary);
  }
  a { color: var(--studio-btn-tonal-text); }

  /* Upgrade & offline / sleeping Device banners */
  .studio-rev-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-3);
    padding: var(--studio-space-2) var(--studio-space-4);
    background: var(--studio-chip-warning-bg);
    border-block-end: 1px solid var(--studio-warning);
    color: var(--studio-chip-warning-text);
    z-index: 40;
  }
  .offline-banner,
  .alert.offline-banner {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-3);
    padding: var(--studio-space-3) var(--studio-space-4);
    border: 1px solid var(--studio-divider);
    border-inline-start: 4px solid var(--studio-warning);
    border-radius: var(--studio-radius-control);
    background: var(--studio-surface);
    color: var(--studio-text);
  }
  .offline-banner-body {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
    flex: 1 1 260px;
  }
  .offline-banner-body > span {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
  }

  @media (prefers-reduced-motion: reduce) {
    :host { scroll-behavior: auto; }
  }

  @media (prefers-contrast: more) {
    :host {
      --studio-scrollbar-thumb: CanvasText;
      --studio-divider: rgba(0, 0, 0, 0.36);
      --studio-card-border: rgba(0, 0, 0, 0.36);
      --studio-field-line: rgba(0, 0, 0, 0.72);
    }
    :host([dark]) {
      --studio-divider: rgba(255, 255, 255, 0.36);
      --studio-card-border: rgba(255, 255, 255, 0.36);
      --studio-field-line: rgba(255, 255, 255, 0.72);
    }
  }

  @media (pointer: coarse) {
    :host {
      --studio-input-font-size: max(1rem, 1em);
      --studio-control-height: 44px;
      --studio-control-height-compact: 44px;
      --studio-grid-tile-action-size: 44px;
      --studio-grid-resize-size: 44px;
      --studio-span-cell-size: 44px;
    }
  }
`,Ra=B`
  @media (forced-colors: active) {
    select:focus-visible,
    .nav-device-switcher:focus-visible,
    input:focus-visible,
    input[type="text"]:focus-visible,
    input[type="search"]:focus-visible,
    input[type="number"]:focus-visible,
    input[type="time"]:focus-visible,
    input[type="password"]:focus-visible,
    textarea:focus-visible,
    button:focus-visible,
    a:focus-visible,
    summary:focus-visible,
    [tabindex]:focus-visible {
      outline: 2px solid Highlight;
      outline-offset: 2px;
    }
    .scope-tab.active,
    .nav-btn.active,
    .segmented button[aria-checked="true"],
    .pinned-page-tab.active,
    .pinned-page-tab[aria-selected="true"],
    .collection-chip-wrap.active,
    .pill.enabled,
    .photo-tile.selected,
    .photo-picker-item.selected,
    .crop-filmstrip-item.active,
    .accent-pill-btn[aria-checked="true"],
    .mdi-picker-btn.selected,
    .combobox-option.active,
    .combobox-option[aria-selected="true"],
    .span-matrix-cell.selected {
      outline: 2px solid Highlight;
      outline-offset: -2px;
      border-color: Highlight;
    }
    .switch {
      border-color: ButtonText;
    }
    .switch::after {
      border: 2px solid ButtonText;
      background: ButtonText;
    }
    .switch:checked {
      border-color: Highlight;
    }
    .switch:checked::after {
      border-color: Highlight;
      background: Highlight;
    }
    .swatch,
    .accent-swatch-dot {
      forced-color-adjust: none;
    }
    .signal-track,
    .upload-progress {
      border: 1px solid CanvasText;
    }
    .signal-fill,
    .upload-progress::-webkit-progress-value,
    .upload-progress::-moz-progress-bar {
      forced-color-adjust: none;
      background: Highlight;
    }
    .status-dot {
      border: 2px solid CanvasText;
    }
    .status-dot.online,
    .status-dot.update {
      border-color: Highlight;
    }
    .pill.drag-over-before,
    .pill.drag-over-after,
    .sortable-row.dragging,
    .pill.dragging {
      outline: 2px solid Highlight;
    }
    dialog.studio-dialog,
    .toast {
      border: 2px solid CanvasText;
    }
    .pinned-device-screen {
      border-color: CanvasText;
    }
    .pinned-page-tab.drop-target {
      outline: 2px dashed Highlight;
      border-color: Highlight;
    }
    .pinned-grid-tile.tile-accent-custom,
    .shortcut-icon-badge.accent-custom {
      border-color: CanvasText;
    }
    .alert-error,
    .alert-warning,
    .chip,
    .nav-badge,
    .pinned-grid-tile.tile-inverted,
    .pinned-grid-tile.tile-inverted.tile-accent-custom,
    .shortcut-icon-badge.badge-inverted,
    .shortcut-icon-badge.badge-inverted[class*="accent-"],
    .pinned-selection-toolbar,
    .group-managed-hint {
      border: 1px solid CanvasText;
    }
    .handoff-active,
    .card.handoff-active,
    .area-presence-box.handoff-active,
    .calibrate-target-box.handoff-active,
    .pinned-grid-tile.is-selected,
    .pinned-grid-tile.tile-inverted.is-selected,
    .pinned-grid-tile.tile-inverted.tile-accent-custom.is-selected {
      border-color: Highlight;
      outline: 2px solid Highlight;
      outline-offset: -2px;
    }
    .pinned-screen-pip.active {
      background: Highlight;
    }
    .btn,
    .btn-icon {
      border: 1px solid ButtonText;
    }
    .btn:disabled,
    .btn-icon:disabled {
      border-color: GrayText;
      color: GrayText;
    }
  }
`;var Lc=B`
  ${Da}
  ${zs}
  ${Ls}
  ${Bs}
  ${Ns}
  ${Us}
  ${Ra}
`;function Hs(t){return Symbol(t)}var ui=class extends Event{context;callback;subscribe;constructor(e,o,i=!0){super("context-request",{bubbles:!0,composed:!0}),this.context=e,this.callback=o,this.subscribe=i}},Fs=class{host;context;value;subscriptions=new Set;onContextRequest=e=>{let o=e;o.context===this.context&&(o.stopPropagation(),o.subscribe?(this.subscriptions.add(o.callback),o.callback(this.value,()=>{this.subscriptions.delete(o.callback)})):o.callback(this.value))};constructor(e,o,i){this.host=e,this.context=o,this.value=i,this.host.addController(this)}setValue(e){if(!Object.is(this.value,e)){this.value=e;for(let o of this.subscriptions)o(this.value)}}hostConnected(){this.host.addEventListener("context-request",this.onContextRequest)}hostDisconnected(){this.host.removeEventListener("context-request",this.onContextRequest),this.subscriptions.clear()}},$s=class{host;context;onValue;unsubscribe;value;constructor(e,o,i){this.host=e,this.context=o,this.onValue=i,this.host.addController(this)}hostConnected(){this.unsubscribe?.(),this.unsubscribe=void 0,this.host.dispatchEvent(new ui(this.context,(e,o)=>{this.unsubscribe&&this.unsubscribe!==o&&this.unsubscribe(),this.unsubscribe=o,this.value=e,this.onValue?.(e),this.host.requestUpdate()},!0))}hostDisconnected(){this.unsubscribe?.(),this.unsubscribe=void 0}};var oo={x:.5,y:.5,zoom:1};function Q(t,e,o){return!Number.isFinite(t)||t<e?e:t>o?o:t}function vt(t){return{x:Q(Number(t?.x??.5),0,1),y:Q(Number(t?.y??.5),0,1),zoom:Q(Number(t?.zoom??1),1,3)}}function Ia(t,e,o,i,s){let r=Number.isFinite(t)&&t>=1?t:1,n=Number.isFinite(e)&&e>=1?e:1,a=Number.isFinite(o)&&o>=1?o:1,l=Number.isFinite(i)&&i>=1?i:1,c=Q(s.zoom,1,3),u=r/n,d=a/l,m,p;u>d?(p=n,m=n*d):(m=r,p=r/d);let h=Math.min(r,m/c),g=Math.min(n,p/c),_=Q(s.x,0,1)*r,f=Q(s.y,0,1)*n,w=Q(_-h/2,0,Math.max(0,r-h)),v=Q(f-g/2,0,Math.max(0,n-g));return{sx:w,sy:v,sw:h,sh:g}}function Uc(t,e,o,i,s,r,n){if(i<=0||s<=0||r<=0||n<=0)return vt(t);let a=Ia(i,s,r,n,t),l=a.sw/(2*i),c=a.sh/(2*s),u=Math.min(.5,l),d=Math.max(.5,1-l),m=Math.min(.5,c),p=Math.max(.5,1-c),h=(a.sx+a.sw/2)/i,g=(a.sy+a.sh/2)/s,_=Q(h-e/r*(a.sw/i),u,d),f=Q(g-o/n*(a.sh/s),m,p);return{x:Math.round(_*1e3)/1e3,y:Math.round(f*1e3)/1e3,zoom:Q(t.zoom,1,3)}}function zc(t){return t==="widescreen"?{width:320,height:180}:{width:260,height:260}}function Ea(t,e,o){if(!t||!e)return{supported:!0};let i=e.proto_rev;if(typeof i!="number"||!Number.isFinite(i)||i<=0)return{supported:!0};if(typeof t.min_protocol_rev=="number"&&i<t.min_protocol_rev)return{supported:!1,hint:R("protocol.requires_rev",{rev:t.min_protocol_rev},o)};let s=t.required_cap;if(s&&Object.hasOwn(Ot,s)&&typeof e.proto_caps=="number"&&Number.isFinite(e.proto_caps)){let r=Ot[s],n=1n<<BigInt(r);if((BigInt(Math.trunc(e.proto_caps))&n)===0n)return{supported:!1,hint:R("protocol.requires_capability",{capability:s},o)}}return{supported:!0}}function q(t,e){let o=t.capability;if(!o||o==="always"||!e)return!0;switch(o){case"round":return e.is_round!==!1;case"imu":return e.has_imu!==!1;case"no_imu":return e.has_imu!==!0;case"battery":return e.has_battery!==!1;case"beacon_battery":return e.has_ble_beacon!==!1&&e.has_battery!==!1;case"hw_jpeg":return e.hw_jpeg===!0;default:return!0}}var io=["calendar_entities","camera_entities","remotes_list","alarm_entities","thermostat_entities","lock_entities","garage_entities","vacuum_entities","broadcast_speakers","broadcast_phrases","doorbell_reply_phrases"],J={camera_entities:T.system_cameras_max,remotes_list:T.system_remotes_max,calendar_entities:C.calendar_sources_max_records,alarm_entities:C.alarms_panels_max,thermostat_entities:C.thermostats_max_records,lock_entities:C.locks_max_records,garage_entities:C.garages_max_records,vacuum_entities:C.vacuums_max_records,broadcast_speakers:T.broadcast_speakers_max,broadcast_phrases:C.broadcast_phrases_max_records,doorbell_reply_phrases:C.doorbell_reply_phrases_max_records};function pi(t){return t==="calendar_entities"||t==="camera_entities"||t==="remotes_list"||t==="alarm_entities"||t==="thermostat_entities"||t==="lock_entities"||t==="garage_entities"||t==="vacuum_entities"||t==="broadcast_speakers"||t==="broadcast_phrases"||t==="doorbell_reply_phrases"}function ee(t,e){let o=[];for(let i of t){let s=String(i||"").trim();if(s&&!o.includes(s)&&(o.push(s),o.length>=e))break}return o}function so(t,e,o,i){let s=ee(t,o),r=Math.max(0,Math.min(e,o-s.length));if(r===0)return{uiList:s,clampedBlankCount:0};if(i&&i.some(n=>!String(n||"").trim())){let n=[],a=0,l=0;for(let c of i){if(n.length>=o)break;if(!String(c||"").trim())l<r&&(n.push(""),l+=1);else if(a<s.length){let u=s[a];u!==void 0&&n.push(u),a+=1}}for(;a<s.length&&n.length<o;){let c=s[a];c!==void 0&&n.push(c),a+=1}for(;l<r&&n.length<o;)n.push(""),l+=1;return{uiList:n,clampedBlankCount:l}}return{uiList:[...s,...Array(r).fill("")],clampedBlankCount:r}}function Le(){return{open:!1,files:[],activeIndex:0,collectionId:"",newCollectionOpen:!1,newCollectionName:"",creatingCollection:!1,previewAspect:"square",uploading:!1,currentIndex:0,totalCount:0,currentPercent:0,draggingFiles:!1,onComplete:null}}function de(){return{open:!1,photoId:"",photo:null,name:"",crop:{...oo},collections:[],previewAspect:"square",busy:!1}}function ce(){return{open:!1,loading:!1,importing:!1,error:"",roots:[],root:"",subpath:"",parentSubpath:null,folders:[],images:[],selectedPaths:[],collectionId:"",useNewFolderCollection:!1,newCollectionName:"",deduplicate:!0,page:1}}function G(){return{open:!1,target:"wallpaper",mode:"photos",collectionId:O,selectedIds:[],search:"",filterCollection:O,busy:!1,loading:!1,error:"",page:1,total:0,totalPages:1,items:[],counts:{},collectionPreviewItems:[],collectionPreviewTotal:0,groupId:"",singleOnly:!1,batchKey:""}}function te(){return{open:!1,kind:"",title:"",consequence:"",confirmLabel:"",cancelLabel:"",danger:!0,blastRadiusCount:null,blastRadiusLabel:"",busy:!1,onConfirm:null,onDownloadBackupFirst:null}}var Oa=Hs("latter-studio-store");var mi=15e3,yt=6e4;function b(t){return!t||typeof t!="object"?!1:String(t.code||"")==="studio_rev_mismatch"}function P(t){return!t||typeof t!="object"?!1:String(t.code||"")==="conflict"}function y(t,e,o){let i=e??R("ws.action_failed",void 0,o);return t?typeof t=="string"?t:typeof t=="object"&&"message"in t&&t.message?String(t.message):i:i}function qs(t,e,o){let i=null,s=new Promise((r,n)=>{i=setTimeout(()=>{n(new Error(o))},e)});return Promise.race([t,s]).finally(()=>{i!==null&&clearTimeout(i)})}var ro=class{hassRef=null;onRevMismatch;getLocaleOverlay;constructor(e,o){this.onRevMismatch=e,this.getLocaleOverlay=o}tr(e,o){return R(e,o,this.getLocaleOverlay?.()??null)}setHass(e){this.hassRef=e}get hass(){return this.hassRef}requireHass(){if(!this.hassRef)throw new Error(this.tr("ws.connection_not_ready"));return this.hassRef}async callWS(e,o=mi){let i=this.requireHass();try{return await qs(i.callWS(e),o,this.tr("ws.timeout"))}catch(s){throw b(s)&&this.onRevMismatch(),s}}async getState(e={}){let o={type:"latter/system/get_state",subentry_id:e.subentryId||null,include_logs:!!e.includeLogs,studio_rev:92};return e.siteId&&(o.site_id=e.siteId),e.resources&&e.resources.length>0&&(o.resources=[...e.resources]),e.includeCatalog!==void 0&&(o.include_catalog=!!e.includeCatalog),e.sections&&e.sections.length>0&&(o.sections=[...e.sections]),this.callWS(o)}async subscribe(e,o){let i=this.requireHass();if(!i.connection)throw new Error(this.tr("ws.connection_unavailable"));let s={type:"latter/system/subscribe",studio_rev:92};e.resources&&e.resources.length>0&&(s.resources=[...e.resources]),e.siteId&&(s.site_id=e.siteId),e.subentryId&&(s.subentry_id=e.subentryId),e.surveySubentryId&&(s.survey_subentry_id=e.surveySubentryId),e.includeCatalog!==void 0&&(s.include_catalog=!!e.includeCatalog),e.includeLocale!==void 0&&(s.include_locale=!!e.includeLocale);let r=i.connection.subscribeMessage(o,s),n=!1;r.then(a=>{if(n)try{a()}catch{}},()=>{});try{return await qs(r,mi,this.tr("ws.timeout"))}catch(a){throw n=!0,b(a)&&this.onRevMismatch(),a}}async runSystemCommand(e,o={},i){if(!$e.has(e))throw new Error(this.tr("ws.unknown_system_command",{cmd:e}));let s=e==="check_system_updates"||e==="import_media_photos"?yt:mi;return this.callWS({type:"latter/system/command",command:e,subentry_id:i||null,payload:o,studio_rev:92},s)}async browsePhotoLibrary(e={}){if(!$e.has("browse_photo_library"))throw new Error(this.tr("ws.contract_command_missing",{cmd:"browse_photo_library"}));let o={};return e.page!==void 0&&(o.page=e.page),e.pageSize!==void 0&&(o.page_size=e.pageSize),e.collection!==void 0&&e.collection!==""&&(o.collection=e.collection),e.query!==void 0&&e.query!==""&&(o.query=e.query),e.excludeDynamic!==void 0&&(o.exclude_dynamic=!!e.excludeDynamic),e.ids!==void 0&&(o.ids=[...e.ids]),this.callWS({type:"latter/system/command",command:"browse_photo_library",subentry_id:null,payload:o,studio_rev:92})}async browseMediaFolder(e,o){if(!$e.has("browse_media_folder"))throw new Error(this.tr("ws.contract_command_missing",{cmd:"browse_media_folder"}));let i={};return e!==void 0&&e!==""&&(i.root=e),o!==void 0&&o!==""&&(i.subpath=o),this.callWS({type:"latter/system/command",command:"browse_media_folder",subentry_id:null,payload:i,studio_rev:92})}async mintCameraPreviewUrl(e){if(!$e.has("mint_camera_preview_url"))throw new Error(this.tr("ws.contract_command_missing",{cmd:"mint_camera_preview_url"}));return this.callWS({type:"latter/system/command",command:"mint_camera_preview_url",subentry_id:null,payload:{camera_entity:e},studio_rev:92})}async runDeviceCommand(e,o,i={}){if(!Io.has(o))throw new Error(this.tr("ws.unknown_device_command",{cmd:o}));if(!e)throw new Error(this.tr("ws.choose_device_first"));return this.callWS({type:"latter/device/command",command:o,subentry_id:e,payload:i,studio_rev:92})}async exportBackup(e,o){if(e==="device"){if(!o)throw new Error(this.tr("ws.choose_device_export"));return this.callWS({type:"latter/device/export",subentry_id:o,studio_rev:92})}return this.callWS({type:"latter/system/export",studio_rev:92})}async importBackup(e){if(e.scope==="device"){if(!e.targetSubentryId)throw new Error(this.tr("ws.choose_device_restore"));return this.callWS({type:"latter/device/import",subentry_id:e.targetSubentryId,bundle:e.bundle,studio_rev:92},yt)}let o={type:"latter/system/import",subentry_id:e.selectedSubentryId||null,bundle:e.bundle,studio_rev:92};return e.expectedConfigRev&&e.expectedConfigRev>0&&(o.expected_config_rev=e.expectedConfigRev),this.callWS(o,yt)}async resetDevice(e){return this.callWS({type:"latter/device/reset",subentry_id:e.subentryId,device_settings:e.deviceSettings,latter_options:e.latterOptions,studio_rev:92},yt)}async signHaPath(e,o=300){let i=await this.callWS({type:"auth/sign_path",path:e,expires:o});if(!i||!i.path)throw new Error(this.tr("ws.sign_path_failed"));return i.path}async getAccessToken(e=!1){let i=this.requireHass().auth;if(!i)throw new Error(this.tr("ws.auth_not_ready"));(e||i.expired)&&typeof i.refreshAccessToken=="function"&&await i.refreshAccessToken();let s=i.data?.access_token;if(!s)throw new Error(this.tr("ws.access_token_unavailable"));return s}async uploadWallpaperMultipart(e){if(!e.file)throw new Error(this.tr("ws.upload_choose_file"));if(e.file.size>Yt)throw new Error(this.tr("ws.upload_too_large"));if(e.signal?.aborted)throw new Error(this.tr("ws.upload_canceled"));let o="/api/latter/wallpaper/upload",i=new FormData;i.append("file",e.file,e.file.name||"photo.jpg"),e.name&&e.name.trim()&&i.append("name",e.name.trim()),e.crop&&(i.append("crop_x",String(e.crop.x)),i.append("crop_y",String(e.crop.y)),i.append("crop_zoom",String(e.crop.zoom))),e.collectionId&&e.collectionId.trim()&&i.append("collection_id",e.collectionId.trim());let s=u=>new Promise((d,m)=>{if(e.signal?.aborted){m(new Error(this.tr("ws.upload_canceled")));return}let p=new XMLHttpRequest,h=()=>{p.abort()},g=()=>{e.signal?.removeEventListener("abort",h)};e.signal?.addEventListener("abort",h,{once:!0}),p.open("POST",o,!0),p.setRequestHeader("Authorization",`Bearer ${u}`),p.responseType="json",p.timeout=yt,p.upload&&e.onProgress&&(p.upload.onprogress=_=>{_.lengthComputable&&_.total>0&&e.onProgress?.(Math.min(100,Math.round(_.loaded/_.total*100)))}),p.onload=()=>{g();let _=p.response&&typeof p.response=="object"?p.response:null;d({status:p.status,body:_})},p.onerror=()=>{g(),m(new Error(this.tr("ws.upload_network_error")))},p.ontimeout=()=>{g(),m(new Error(this.tr("ws.upload_timed_out")))},p.onabort=()=>{g(),m(new Error(this.tr("ws.upload_canceled")))},p.send(i)}),r=await this.getAccessToken(!1);if(e.signal?.aborted)throw new Error(this.tr("ws.upload_canceled"));let n=await s(r);if(n.status===401&&typeof this.hassRef?.auth?.refreshAccessToken=="function"){if(r=await this.getAccessToken(!0),e.signal?.aborted)throw new Error(this.tr("ws.upload_canceled"));n=await s(r)}let{status:a,body:l}=n;if(a>=200&&a<300)return e.onProgress?.(100),{ok:!0,...l?.id?{id:String(l.id)}:{},...l?.photo_id?{photo_id:String(l.photo_id)}:{},...l?.filename?{filename:String(l.filename)}:{},...l?.wallpaper_token?{wallpaper_token:String(l.wallpaper_token)}:{},...l?.photo&&typeof l.photo=="object"?{photo:l.photo}:{},...Array.isArray(l?.photo_collections)?{photo_collections:l.photo_collections}:{}};let c=l?.error?String(l.error):l?.message?String(l.message):this.tr("ws.upload_http_error",{status:a});throw new Error(c)}};var La=1e4,Ba=["discovered_ble_devices","discovered_latter_devices","ignored_latter_devices"],hi=new WeakSet;function ve(t,e){t.selectedBackupFile=null,t.activeCameraPreviewEntity="",t.cameraPreviewUrl="";for(let o of io)t.pendingBlankListSlots[o]=0;t.systemPinDraft="",t.modalError="",t.clearFieldError(),t.confirmModal.open&&!t.confirmModal.busy&&(t.confirmModal=te()),t.colorWheelModal.open&&!t.colorWheelModal.busy&&(t.cancelTransientTimer("color_wheel_raf"),t.colorWheelModal={...t.colorWheelModal,open:!1,targetSubentryId:"",busy:!1}),t.cameraConfigModal.open&&(t.cameraConfigModal={...t.cameraConfigModal,open:!1}),t.addBleModal.open&&!t.addBleModal.busy&&(t.addBleModal={...t.addBleModal,open:!1,busy:!1}),t.photoEditModal.open&&!t.photoEditModal.busy&&(t.photoEditModal=de()),t.photoPickerModal.open&&!t.photoPickerModal.busy&&(t.photoPickerModal=G()),t.mediaImportModal.open&&!t.mediaImportModal.importing&&(t.mediaImportModal=ce(),t.mediaImportProgress=null),t.appConfigModal.open&&(t.cancelTransientTimer("pinned_grid_drag"),t.appConfigModal={open:!1,app:null},t.pinnedActivePage=0,t.pinnedExtraPages=0,t.pinnedSelectedIndex=null),t.shortcutModal.open&&(t.cancelTransientTimer("shortcut_icon_search"),t.shortcutModal={...t.shortcutModal,open:!1},t.returnToPinnedModal=!1,t.pinnedExtraPagesBeforeShortcutModal=null),t.saveGroupModal.open&&!t.saveGroupModal.busy&&(t.saveGroupModal={...t.saveGroupModal,open:!1,busy:!1}),t.resetModal.open&&!t.resetModal.busy&&(t.resetModal={...t.resetModal,open:!1,busy:!1}),e&&(t.bleSurveyFrozen.clear(),t.bleLiveStreamActive=!0)}function Vs(t){let e=()=>t.currentScope==="device"&&t.currentViewId==="discovered_devices"&&!t.discoveredBlePaused&&!!t.host.isConnected&&!t.studioRevMismatch;if(!e()){t.cancelTransientTimer("discovered_ble_poll");return}if(hi.has(t))return;hi.add(t);let o=()=>{if(!e()){t.cancelTransientTimer("discovered_ble_poll");return}typeof document<"u"&&document.visibilityState==="hidden"||t.refreshPartialSections(Ba)},i=()=>{typeof document<"u"&&document.visibilityState==="visible"&&o()},s=setInterval(o,La);typeof document<"u"&&typeof document.addEventListener=="function"&&document.addEventListener("visibilitychange",i),t.registerTransientTimer("discovered_ble_poll",()=>{hi.delete(t),clearInterval(s),typeof document<"u"&&typeof document.removeEventListener=="function"&&document.removeEventListener("visibilitychange",i)})}function Gs(t,e){let o=String(e||"").trim().toLowerCase();for(let[i,s]of Object.entries(t))if(s===o)return i;return null}function We(t,e,o){return t==="select_device_prompt"||t==="discovered_devices"||t==="dashboard"||t==="presence"||t==="system"?!0:o!=="ble_tag"}function Ks(t,e){return t.state?.subentry_id!==t.activeSubentryId?t.state?.system_devices?.find(i=>i.subentry_id===t.activeSubentryId)?.kind==="ble_tag"?We(e,void 0,"ble_tag"):We(e,void 0,void 0):We(e,t.state?.capabilities,t.state?.config?.kind)}function Na(t,e,o){let i=e.scrollIntoView(o);if(i instanceof Promise)return i;let s=[];globalThis.window&&typeof globalThis.window.addEventListener=="function"&&s.push(globalThis.window);let r=t.host.renderRoot||t.host.shadowRoot,n=(typeof e.closest=="function"?e.closest(".main-area"):null)||(typeof r?.querySelector=="function"?r.querySelector(".main-area"):null);return n&&typeof n.addEventListener=="function"&&s.push(n),s.length===0?Promise.resolve():new Promise(a=>{let l=!1,c,u=()=>{if(!l){l=!0,clearTimeout(c);for(let m of s)m.removeEventListener("scrollend",u),m.removeEventListener("scroll",d);t.cancelTransientTimer("scroll_into_view"),a()}},d=()=>{clearTimeout(c),c=setTimeout(u,100)};t.registerTransientTimer("scroll_into_view",u);for(let m of s)m.addEventListener("scrollend",u,{once:!0}),m.addEventListener("scroll",d,{passive:!0});c=setTimeout(u,100)})}function je(t,e){if(!t||!e)return null;let o=typeof t.getElementById=="function"?t.getElementById(e):null;if(o)return o;if(typeof t.querySelectorAll!="function")return null;let i=Array.from(t.querySelectorAll("*"));for(let s=0;s<i.length;s+=1){let n=i[s]?.shadowRoot;if(!n)continue;let a=typeof n.getElementById=="function"?n.getElementById(e):null;if(a)return a;typeof n.querySelectorAll=="function"&&i.push(...Array.from(n.querySelectorAll("*")))}return null}function Ws(t,e){if(t.pendingDomRevert){let o=t.pendingDomRevert;t.pendingDomRevert=null;let i=t.host.renderRoot;if(i)for(let[s,r]of Object.entries(o.controlIds)){let n=je(i,s);n&&(typeof r=="boolean"&&"checked"in n?n.checked=r:n.value=String(r))}}if(t.pendingScrollCardId){let o=t.pendingScrollCardId,i=t.host.renderRoot||t.host.shadowRoot,s=je(i,o),r=typeof i?.querySelector=="function"?i.querySelector("latter-system-presence-view"):null;if(!s&&(r&&(!r.shadowRoot||r.shadowRoot.childElementCount===0))||(t.pendingScrollCardId=""),s&&typeof s.scrollIntoView=="function"){let a=++e.scrollGen,l=eo();Na(t,s,{behavior:l?"auto":"smooth",block:"start"}).then(()=>{if(!(a!==e.scrollGen||t.host.isConnected===!1||!t.handoffTargetIds.has(o))&&typeof s.focus=="function"){typeof s.hasAttribute=="function"&&!s.hasAttribute("tabindex")&&s.setAttribute?.("tabindex","-1");try{s.focus({preventScroll:!0})}catch{s.focus()}}})}}e.handoffArming=!1}function js(t,e,o="",i){let s=String(o||"").trim();t.pendingScrollCardId=s;let r=i&&i.length>0?i:s?[s]:[];for(let n of r){let a=String(n||"").trim();a&&t.handoffTargetIds.add(a)}t.handoffTargetIds.size>0&&(e.handoffArming=!0,t.host.requestUpdate())}function Ys(t,e,o){if(e.handoffArming||t.handoffTargetIds.size===0)return;let i=typeof o.composedPath=="function"?o.composedPath():[],s=i[0]??o.target;if(!s||typeof s.tagName!="string")return;let r=s.tagName.toUpperCase();if(r!=="BUTTON"&&r!=="INPUT"&&r!=="SELECT"&&r!=="TEXTAREA"&&r!=="SUMMARY"&&r!=="A")return;for(let a of i)if(a instanceof Element&&a.id&&t.handoffTargetIds.has(a.id))return;let n=s;for(;n;){if(n.id&&t.handoffTargetIds.has(n.id))return;n=n.parentElement}t.handoffTargetIds.clear(),t.host.requestUpdate()}function Xs(t,e,o,i){let s=String(e||"").trim(),r=String(o||"").trim();s&&s!==r&&(i?.discardPrevPending?(t.entity.discardDeviceBucket(s),t.entity.clearPendingEntityStates(s)):t.entity.flushDeviceBucket(s)),s!==r&&(t.devicePinDraft="",t.showDevicePin=!1,t.showSystemPin=!1,t.worldClockNewLabel="",t.worldClockNewZone="",t.worldClockRowKeys=[],t.overviewAlarmsOpen=!1,t.appConfigModal={open:!1,app:null},t.cancelTransientTimer("pinned_grid_drag"),t.pinnedActivePage=0,t.pinnedExtraPages=0,t.pinnedSelectedIndex=null,t.pinnedExtraPagesBeforeShortcutModal=null,t.confirmModal.open&&!t.confirmModal.busy&&(t.confirmModal=te()),t.colorWheelModal.open&&t.colorWheelModal.targetScope==="device"&&!t.colorWheelModal.busy&&(t.cancelTransientTimer("color_wheel_raf"),t.colorWheelModal={...t.colorWheelModal,open:!1,targetSubentryId:"",busy:!1}),t.cameraConfigModal={...t.cameraConfigModal,open:!1},t.photoPickerModal=G(),(t.photoUploadModal.onComplete||t.photoUploadModal.onCancel)&&(t.photoUploadModal={...t.photoUploadModal,onComplete:null,onCancel:null}),t.shortcutModal={...t.shortcutModal,open:!1},t.cancelTransientTimer("shortcut_icon_search"),t.saveGroupModal={...t.saveGroupModal,open:!1,busy:!1},t.resetModal={...t.resetModal,open:!1,busy:!1},t.returnToPinnedModal=!1,t.clearFieldError("dev-security-pin-input"),ve(t,!1),t.clearHandoffTargets()),t.activeSubentryId=r,t.deviceSelected=!!r,t.deviceLoading=!!(r&&t.state?.subentry_id!==r),t.syncLiveClockTimer()}function Zs(t,e,o,i){let s=String(o?.path??"");if(!s&&!o&&typeof globalThis.location?.pathname=="string"){let m=globalThis.location.pathname;m.startsWith("/latter/")&&(s=m.slice(8))}let r=s.split("/").filter(Boolean).map(m=>{try{return decodeURIComponent(m)}catch{return m}}),n=t.currentScope,a=t.currentViewId,l=t.activeSubentryId,c=r[0],u=r[1],d=r[2];e.routeApplying=!0;try{if(c==="devices"&&u?.toLowerCase()==="discovered")n==="system"&&t.entity.flushSystemSettings(),t.onActiveDeviceChanged(l,""),(n!=="device"||a!=="discovered_devices")&&t.clearHandoffTargets(),t.currentScope="device",t.currentViewId="discovered_devices";else if(c==="devices"&&u){let m=u;if(t.state&&Array.isArray(t.state.system_devices)&&!t.state.system_devices.some(g=>g.subentry_id===m)){n==="system"&&t.entity.flushSystemSettings(),t.redirectInvalidDeviceRoute(m);return}n==="system"&&t.entity.flushSystemSettings();let p=Gs(Xt,d||"overview")||"dashboard";t.onActiveDeviceChanged(l,m);let h=t.deviceHasView(p)?p:"dashboard";(n!=="device"||a!==h||l!==m)&&t.clearHandoffTargets(),t.currentScope="device",t.currentViewId=h,h!==p&&fe(`/latter/devices/${encodeURIComponent(m)}/${Xt[h]}`,!0)}else if(c==="system"){t.onActiveDeviceChanged(l,"");let m=Gs(Zt,u||"overview")||"system_overview";n!=="system"||a!==m?t.clearHandoffTargets():m!=="area_tracking"&&(t.bleCalibrateHandoffActive=!1),t.currentScope="system",t.currentViewId=m,m==="area_tracking"&&t.ensureDefaultSurveyDevice()}else n==="system"&&t.entity.flushSystemSettings(),t.onActiveDeviceChanged(l,""),(n!=="device"||a!=="select_device_prompt")&&t.clearHandoffTargets(),t.currentScope="device",t.currentViewId="select_device_prompt";(n!==t.currentScope||a!==t.currentViewId)&&ve(t,a==="area_tracking"&&t.currentViewId!=="area_tracking"),t.syncLiveClockTimer(),t.syncDiscoveredBlePollTimer(),t.host.requestUpdate()}finally{e.routeApplying=!1}i?.subscribe!==!1&&t.host.isConnected&&t.ws.hass&&!t.studioRevMismatch&&t.ensureSubscription(!1)}function Qs(t,e){let o=t.currentViewId,i=e??t.activeSubentryId;t.onActiveDeviceChanged(i,"",{discardPrevPending:!0}),ve(t,o==="area_tracking"),t.currentScope="device",t.currentViewId="select_device_prompt",t.syncDiscoveredBlePollTimer(),fe("/latter/devices",!0),i&&t.showToast(t.t("sync.device_not_found"),!1),t.host.requestUpdate(),t.host.isConnected&&t.ws.hass&&!t.studioRevMismatch&&t.ensureSubscription(!1)}function Js(t,e,o=!1){if(e.routeApplying)return;let i="/latter/devices";if(t.currentScope==="system")i=`/latter/system/${Zt[t.currentViewId]||"overview"}`;else if(t.currentViewId==="discovered_devices")i="/latter/devices/discovered";else if(t.deviceSelected&&t.activeSubentryId&&t.currentViewId!=="select_device_prompt"){let s=Xt[t.currentViewId]||"overview";i=`/latter/devices/${encodeURIComponent(t.activeSubentryId)}/${s}`}globalThis.location?.pathname!==i&&fe(i,o)}function er(t){let e=t.currentScope,o=t.currentViewId;t.currentScope==="system"&&t.entity.flushSystemSettings(),t.onActiveDeviceChanged(t.activeSubentryId,""),t.clearHandoffTargets(),t.currentScope="device",t.currentViewId="select_device_prompt",(e!==t.currentScope||o!==t.currentViewId)&&ve(t,o==="area_tracking"),t.syncLiveClockTimer(),t.syncDiscoveredBlePollTimer(),t.syncUrl(),t.host.requestUpdate(),t.ensureSubscription(!1)}function tr(t,e=""){let o=t.currentScope,i=t.currentViewId;t.currentScope==="system"&&t.entity.flushSystemSettings(),t.onActiveDeviceChanged(t.activeSubentryId,""),t.clearHandoffTargets(),t.currentScope="device",t.currentViewId="discovered_devices",(o!==t.currentScope||i!==t.currentViewId)&&ve(t,i==="area_tracking"),t.syncLiveClockTimer(),t.syncDiscoveredBlePollTimer(),t.syncUrl(),t.host.requestUpdate(),t.applySectionHandoff(e),t.ensureSubscription(!1)}function or(t,e,o){let i=t.currentScope,s=t.currentViewId;e==="device"&&t.currentScope!=="device"?t.entity.flushSystemSettings():e==="system"&&t.onActiveDeviceChanged(t.activeSubentryId,""),t.clearHandoffTargets(),t.currentScope=e,o?t.currentViewId=o:e==="system"?t.currentViewId="system_overview":t.currentViewId=t.deviceSelected&&t.activeSubentryId?"dashboard":"select_device_prompt",(i!==t.currentScope||s!==t.currentViewId)&&ve(t,s==="area_tracking"&&t.currentViewId!=="area_tracking"),t.currentViewId==="area_tracking"&&t.ensureDefaultSurveyDevice(),t.syncLiveClockTimer(),t.syncDiscoveredBlePollTimer(),t.syncUrl(),t.host.requestUpdate(),t.ensureSubscription(!1)}function ir(t,e){if(e==="select_device_prompt"){t.openDevicesLanding();return}if(e==="discovered_devices"){t.openDiscoveredDevices();return}let o=t.currentScope,i=t.currentViewId;t.clearHandoffTargets();let s=Object.prototype.hasOwnProperty.call(Zt,e);s?t.onActiveDeviceChanged(t.activeSubentryId,""):t.currentScope==="system"&&t.entity.flushSystemSettings(),t.currentScope=s?"system":"device",t.currentViewId=e,(o!==t.currentScope||i!==t.currentViewId)&&ve(t,i==="area_tracking"&&t.currentViewId!=="area_tracking"),e==="area_tracking"&&t.ensureDefaultSurveyDevice(),t.syncLiveClockTimer(),t.syncDiscoveredBlePollTimer(),t.syncUrl(),t.host.requestUpdate(),t.ensureSubscription(!1)}async function sr(t,e,o="dashboard"){let i=String(e||"").trim();if(!i)return;let s=t.currentScope,r=t.currentViewId;t.currentScope==="system"&&t.entity.flushSystemSettings(),t.onActiveDeviceChanged(t.activeSubentryId,i),t.currentScope="device";let n=o==="select_device_prompt"||o==="discovered_devices"?"dashboard":o;t.currentViewId=t.deviceHasView(n)?n:"dashboard",(s!==t.currentScope||r!==t.currentViewId)&&ve(t,r==="area_tracking"),t.syncLiveClockTimer(),t.syncDiscoveredBlePollTimer(),t.syncUrl(),t.host.requestUpdate(),await t.ensureSubscription(!1)}function rr(t,e=!1){let o=t.state?.links,i=e?o?.latter_device_id||o?.esphome_device_id||"":o?.esphome_device_id||o?.latter_device_id||"";i?fe(`/config/devices/device/${encodeURIComponent(i)}`,!1):fe("/config/integrations/integration/latter",!1)}var nr=new WeakMap;function dr(t){let e=nr.get(t);return e||(e={scannerPending:new Map,scannerChains:new Map,fusionPending:new Map,fusionChains:new Map},nr.set(t,e)),e}function _i(t,e){return t.calibratingAllIlluminance?!0:!!(e&&t.calibratingIlluminanceAreas.has(String(e)))}var gi="latter.studio.ble_survey_subentry_id";function bt(){try{let t=globalThis.localStorage;return!t||typeof t.getItem!="function"?"":String(t.getItem(gi)||"").trim()}catch{return""}}function Ua(t){try{let e=globalThis.localStorage;if(!e)return;let o=String(t||"").trim();o&&typeof e.setItem=="function"?e.setItem(gi,o):!o&&typeof e.removeItem=="function"&&e.removeItem(gi)}catch{}}function cr(t,e){let o=String(e||"").trim();t.bleSurveySubentryId=o,Ua(o),t.host.requestUpdate(),t.ensureSubscription(!1)}function ur(t,e,o=!1){t.bleCalibrateAreaId=String(e||""),o&&(t.handoffTargetIds.clear(),t.bleCalibrateHandoffActive=!0),t.host.requestUpdate(),o&&typeof globalThis.requestAnimationFrame=="function"&&globalThis.requestAnimationFrame(()=>{let i=t.host.renderRoot||t.host.shadowRoot,s=je(i,"card-ble-calibration")||je(i,"ble-calibrate-target-box");s&&typeof s.scrollIntoView=="function"&&s.scrollIntoView({behavior:eo()?"auto":"smooth",block:"start"});let r=je(i,"ble-calibrate-area-select");if(r&&typeof r.focus=="function")try{r.focus({preventScroll:!0})}catch{r.focus()}})}function pr(t,e){if(!e){t.bleSurveyFrozen.clear();for(let o of t.state?.system_devices||[])o.subentry_id&&t.bleSurveyFrozen.set(o.subentry_id,{rows:(o.ble_survey_rows||[]).map(i=>({...i})),packetsSeen:o.ble_packets_seen??0,activeAreaName:o.active_area_name||""});t.bleLiveStreamActive=!1,t.host.requestUpdate(),t.ensureSubscription(!1);return}t.bleSurveyFrozen.clear(),t.bleLiveStreamActive=!0,t.host.requestUpdate(),t.ensureSubscription(!1)}function fi(t){return(t.state?.system_devices||[]).filter(i=>i.ble_tracked||i.kind==="ble_tag").find(i=>i.subentry_id===t.bleSurveySubentryId)}function ar(t,e,o){if(t.patchState(i=>({...i,system_devices:(i.system_devices||[]).map(s=>{if(!Array.isArray(s.ble_survey_rows)||s.ble_survey_rows.length===0)return s;let r=!1,n=s.ble_survey_rows.map(a=>String(a.scanner_source||"").trim().toLowerCase()!==e?a:(r=!0,{...a,offset_db:o,effective_rssi:typeof a.raw_rssi=="number"?a.raw_rssi+o:a.effective_rssi}));return r?{...s,ble_survey_rows:n}:s})})),!t.bleLiveStreamActive)for(let i of t.bleSurveyFrozen.values())i.rows=i.rows.map(s=>String(s.scanner_source||"").trim().toLowerCase()===e?{...s,offset_db:o,effective_rssi:typeof s.raw_rssi=="number"?s.raw_rssi+o:s.effective_rssi}:s)}function mr(t,e,o){let i=String(e||"").trim();if(!i)return t.showToast(t.t("presence_sys.missing_scanner_source"),!0),Promise.resolve();let s=i.toLowerCase(),r=dr(t);ar(t,s,o),r.scannerPending.set(s,o);let n=r.scannerChains.get(s);if(n)return n;let a=(async()=>{try{for(;r.scannerPending.has(s);){let l=r.scannerPending.get(s);r.scannerPending.delete(s),await t.entity.flushSystemSettings();let c=t.state?.system_config_rev??0,u=await t.ws.runSystemCommand("set_ble_scanner_offset",{scanner_source:i,offset_db:l,...c>0?{expected_config_rev:c}:{}},t.activeSubentryId||null);if(t.host.isConnected===!1)return;if(u){if(!t.bleLiveStreamActive&&Array.isArray(u.system_devices))for(let m of u.system_devices){if(!m.subentry_id)continue;let p=t.bleSurveyFrozen.get(m.subentry_id);if(!p)continue;let h=(m.ble_survey_rows||[]).find(g=>String(g.scanner_source||"").trim().toLowerCase()===s);h&&(p.rows=p.rows.map(g=>String(g.scanner_source||"").trim().toLowerCase()!==s?g:{...g,offset_db:h.offset_db,effective_rssi:h.effective_rssi}))}t.ingestPayload(u,!1);let d=r.scannerPending.get(s);d!==void 0&&ar(t,s,d)}r.scannerPending.has(s)||t.showSavedToast()}}catch(l){if(r.scannerPending.delete(s),b(l)||t.studioRevMismatch||(await t.refreshState(),t.host.isConnected===!1))return;P(l)?t.showToast(t.t("sync.conflict_reloaded"),!0):t.showToast(y(l,t.t("presence_sys.scanner_offset_failed")),!0)}finally{r.scannerChains.delete(s)}})();return r.scannerChains.set(s,a),a}async function hr(t,e){let o=t.state?.system_devices,i=Array.isArray(o)?fi(t)||o.find(r=>r.ble_tracked||r.kind==="ble_tag"):void 0,s=Array.isArray(o)?i?.subentry_id||"":t.bleSurveySubentryId;if(!s){t.showToast(t.t("presence_sys.select_calibration_device_first"),!0);return}await t.runGuardedCommand("capture_ble_area_signature",async()=>{try{await t.entity.flushSystemSettings();let r=t.state?.system_config_rev??0,n=await t.ws.runSystemCommand("capture_ble_area_signature",{area_id:e,survey_subentry_id:s,...r>0?{expected_config_rev:r}:{}},t.activeSubentryId||null);t.bleCalibrateHandoffActive=!1,n?t.ingestPayload(n,!1):t.host?.requestUpdate?.(),t.showToast(t.t("presence_sys.signature_captured"))}catch(r){if(b(r)||t.studioRevMismatch)return;if(P(r)){await t.refreshState(),t.showToast(t.t("sync.conflict_reloaded"),!0);return}t.showToast(y(r,t.t("presence_sys.signature_capture_failed")),!0)}})}async function vi(t,e){let o=String(e||"").trim();if(o)try{await t.entity.flushSystemSettings();let i=t.state?.system_config_rev??0,s=await t.ws.runSystemCommand("clear_ble_area_signature",{area_id:o,...i>0?{expected_config_rev:i}:{}},t.activeSubentryId||null);s&&t.ingestPayload(s,!1),t.showToast(t.t("presence_sys.signature_cleared"))}catch(i){if(b(i)||t.studioRevMismatch)return;if(P(i)){await t.refreshState(),t.showToast(t.t("sync.conflict_reloaded"),!0);return}t.showToast(y(i,t.t("presence_sys.signature_clear_failed")),!0)}}function gr(t,e,o){let i=String(e||"").trim();if(!i)return;let s=o||i;t.openConfirm({kind:"clear_ble_signature",title:t.t("confirm.clear_ble_signature.title",{area:s}),consequence:t.t("confirm.clear_ble_signature.body",{area:s}),confirmLabel:t.t("confirm.clear_ble_signature.confirm"),danger:!0,onConfirm:async()=>{await vi(t,i)}})}function lr(t,e,o){t.patchState(i=>{let s=i.live?.area_presence_grid;if(!Array.isArray(s))return i;let r=!1,n=s.map(a=>a.area_id!==e?a:(r=!0,{...a,...o.mode!==void 0?{fusion_mode:o.mode}:{},...o.threshold_pct!==void 0?{fusion_threshold_pct:o.threshold_pct}:{},...o.sensors!==void 0?{fusion_sensors:[...o.sensors]}:{}}));return r?{...i,live:{...i.live,area_presence_grid:n}}:i})}function _r(t,e,o){let i=String(e||"").trim();if(!i)return Promise.resolve();let s=dr(t);lr(t,i,o);let n={...s.fusionPending.get(i)||{},...o.mode!==void 0?{mode:o.mode}:{},...o.threshold_pct!==void 0?{threshold_pct:o.threshold_pct}:{},...o.sensors!==void 0?{sensors:[...o.sensors]}:{}};s.fusionPending.set(i,n);let a=s.fusionChains.get(i);if(a)return a;let l=(async()=>{try{for(;s.fusionPending.has(i);){let c=s.fusionPending.get(i);s.fusionPending.delete(i),await t.entity.flushSystemSettings();let u=t.state?.system_config_rev??0,d=await t.ws.runSystemCommand("set_area_fusion",{area_id:i,...c,...u>0?{expected_config_rev:u}:{}},t.activeSubentryId||null);if(t.host.isConnected===!1)return;if(d){t.ingestPayload(d,!1);let m=s.fusionPending.get(i);m&&lr(t,i,m)}s.fusionPending.has(i)||t.showSavedToast()}}catch(c){if(s.fusionPending.delete(i),b(c)||t.studioRevMismatch||(await t.refreshState(),t.host.isConnected===!1))return;P(c)?t.showToast(t.t("sync.conflict_reloaded"),!0):t.showToast(y(c,t.t("presence_sys.area_fusion_failed")),!0)}finally{s.fusionChains.delete(i)}})();return s.fusionChains.set(i,l),l}async function fr(t,e,o){try{await t.entity.flushSystemSettings();let i=t.state?.system_config_rev??0,s=await t.ws.runSystemCommand("set_area_illuminance",{area_id:e,...o,...i>0?{expected_config_rev:i}:{}},t.activeSubentryId||null);s&&t.ingestPayload(s,!1),t.showSavedToast()}catch(i){if(b(i)||t.studioRevMismatch)return;if(P(i)){await t.refreshState(),t.showToast(t.t("sync.conflict_reloaded"),!0);return}t.showToast(y(i,t.t("presence_sys.area_lux_failed")),!0)}}async function vr(t,e,o){try{await t.entity.flushSystemSettings();let i=t.state?.system_config_rev??0,s=await t.ws.runSystemCommand("set_area_climate",{area_id:e,...o,...i>0?{expected_config_rev:i}:{}},t.activeSubentryId||null);s&&t.ingestPayload(s,!1),t.showSavedToast()}catch(i){if(b(i)||t.studioRevMismatch)return;if(P(i)){await t.refreshState(),t.showToast(t.t("sync.conflict_reloaded"),!0);return}t.showToast(y(i,t.t("presence_sys.area_climate_failed")),!0)}}async function yr(t,e,o){if(!_i(e,o)){o?e.calibratingIlluminanceAreas.add(o):e.calibratingAllIlluminance=!0,t.host.requestUpdate();try{await t.entity.flushSystemSettings();let i={};o&&(i.area_id=o);let s=await t.ws.runSystemCommand("calibrate_area_illuminance",i,t.activeSubentryId||null);s&&t.ingestPayload(s,!1);let r=s,n=Array.isArray(r?.calibrated)?r.calibrated:[],a=Array.isArray(r?.skipped)?r.skipped.map(c=>String(c||"").trim()).filter(Boolean):[],l=n[0];if(n.length===1&&l){let c=String(l.unit||"lx");a.length>0?t.showToast(t.t("presence_sys.calibrate_lux_one_done_skipped",{area:String(l.area_name||""),dark:String(l.dark_lux??0),bright:String(l.bright_lux??40),unit:c,skipped:a.length,areas:a.join(", ")}),!1):t.showToast(t.t("presence_sys.calibrate_lux_one_done",{area:String(l.area_name||""),dark:String(l.dark_lux??0),bright:String(l.bright_lux??40),unit:c}),!1)}else n.length>1&&(a.length>0?t.showToast(t.t("presence_sys.calibrate_lux_done_skipped",{count:n.length,skipped:a.length,areas:a.join(", ")}),!1):t.showToast(t.t("presence_sys.calibrate_lux_done",{count:n.length}),!1))}catch(i){if(b(i)||t.studioRevMismatch)return;t.showToast(y(i,t.t("presence_sys.calibrate_lux_failed")),!0)}finally{o?e.calibratingIlluminanceAreas.delete(o):e.calibratingAllIlluminance=!1,t.host.requestUpdate()}}}var za=/^#[0-9A-Fa-f]{6}$/,Fa=Math.sqrt(1.05*.05)-.05;function St(t){let e=String(t??"").trim();return za.test(e)?e.toUpperCase():""}function Sr(t){return St(t)!==""}function $a(t){let e=St(t);if(!e)return"#ffffff";let o=a=>{let l=a/255;return l<=.04045?l/12.92:((l+.055)/1.055)**2.4},i=o(Number.parseInt(e.slice(1,3),16)),s=o(Number.parseInt(e.slice(3,5),16)),r=o(Number.parseInt(e.slice(5,7),16));return .2126*i+.7152*s+.0722*r>Fa?"#000000":"#ffffff"}function nu(t){let e=St(t);if(!e)return"";let o=$a(e);return`--tile-custom-accent: ${e}; --tile-custom-accent-fg: ${o};`}function U(t,e,o){return Number.isFinite(t)?Math.max(e,Math.min(o,Math.trunc(t))):e}function wt(t,e,o){return typeof t=="number"&&Number.isInteger(t)&&t>=e&&t<=o}function no(t,e){return typeof t!="number"||!Number.isFinite(t)?1:U(Math.trunc(t),1,e)}function br(t){return wt(t.page,0,D-1)&&wt(t.col,0,W-1)&&wt(t.row,0,j-1)}function Ye(t,e,o,i,s){let r=0;for(let n=e;n<e+i;n+=1)for(let a=t;a<t+o;a+=1)r|=1<<n*s+a;return r}function wr(t,e,o,i,s,r,n,a){return t<s+n&&t+o>s&&e<r+a&&e+i>r}function Ha(t,e,o=266,i=0,s=!1){let r=o>50?Math.trunc(o):266,n=i>0?Math.trunc(i):s?145:100,a=s||n>=120?900:760,l=Math.trunc((r*n*10+133)/266),c=t>120&&e>120?Math.min(t,e):0,u=s&&c>0?Math.trunc((c*1e3+260)/520):0;return Math.max(l,a,u)}function qa(t,e,o,i=266,s=0,r=!1){let n=Ha(t,e,i,s,r),a=Math.trunc((t*1e3+Math.trunc(n/2))/n),l=Math.trunc((e*1e3+Math.trunc(n/2))/n);if(o)return{cols:2,rows:e<400||l<400?2:3};let c=a>=800||t>=800&&e>=480?4:t>=600&&e>=600?3:2,u=t>=800&&e<540?2:3;return{cols:c,rows:u}}function ue(t){let e=wt(t?.grid_cols,2,W)?t.grid_cols:null,o=wt(t?.grid_rows,2,j)?t.grid_rows:null;if(e!==null&&o!==null)return{cols:e,rows:o};let i=t?.is_round===!0,s=typeof t?.screen_w=="number"&&Number.isFinite(t.screen_w)&&t.screen_w>0?Math.round(t.screen_w):0,r=typeof t?.screen_h=="number"&&Number.isFinite(t.screen_h)&&t.screen_h>0?Math.round(t.screen_h):0,n=s||r||480,a=r||(i?n:n>=800?Math.round(n*.6):n),l=typeof t?.ppi=="number"&&Number.isFinite(t.ppi)?Math.trunc(t.ppi):266,c=typeof t?.view_scale_pct=="number"&&Number.isFinite(t.view_scale_pct)?Math.trunc(t.view_scale_pct):0,u=t?.is_stationary===!0,d=qa(n,a,i,l,c,u);return{cols:e??d.cols,rows:o??d.rows}}function au(t){let{cols:e,rows:o}=ue(t),i=t?.is_round===!0,s=typeof t?.screen_w=="number"&&Number.isFinite(t.screen_w)&&t.screen_w>0?Math.round(t.screen_w):0,r=typeof t?.screen_h=="number"&&Number.isFinite(t.screen_h)&&t.screen_h>0?Math.round(t.screen_h):0,n=s>0&&r>0,a,l;if(i){let k=s||r||466;a=k,l=k}else s>0&&r>0?(a=s,l=r):s>0?(a=s,l=e>=4?Math.round(s*.6):s):r>0?(a=r,l=r):e>=4?(a=1024,l=600):e===3?(a=720,l=720):(a=480,l=480);let c=Math.min(a,l),u=Math.floor(c/2),d=0;i?d=u:typeof t?.corner_r=="number"&&Number.isFinite(t.corner_r)&&t.corner_r>=0&&(d=U(Math.round(t.corner_r),0,u));let m;if(i)m="50%";else if(d>0){let k=(d/a*100).toFixed(2),A=(d/l*100).toFixed(2);m=`${k}% / ${A}%`}else m="var(--studio-grid-bezel-flat-radius)";let p,h,g,_,f;if(i){p=9.5,h=6,g=o<=2?21.5:19,_=g;let k=.5-.022,A=Math.max(0,.5-g/100),E=A<k?Math.sqrt(k*k-A*A):.35;f=Number(((.5-E)*100).toFixed(2))}else{let k=c>0?d/c:0;p=k>=.2?6.2:5.6,h=k>=.2?5.2:3.2,g=k>=.14?17:14.5,_=k>=.2?15.5:k>=.12?12.3:7.4;let A=Math.max(8,Math.round(c*.02)),E=L=>{if(d<=A)return A;let z=0;if(L<d?z=d-L:L>l-d&&(z=L-(l-d)),z<=0)return A;let ke=d-A;return z>=ke?d:Math.max(A,d-Math.sqrt(ke*ke-z*z))},V=Math.max(18,Math.min(34,Math.round(c*.045))),K=Math.max(V,E(l*g/100),E(l*(100-_)/100));f=Number((K/a*100).toFixed(2))}let w=a/l,v=i?460:440,x=580,S=U(Math.round(Math.min(x,v*w)),280,x);return{screenW:a,screenH:l,isRound:i,cornerR:d,cols:e,rows:o,frameMaxWidthPx:S,borderRadiusCss:m,insetXPercent:f,insetTopPercent:g,insetBottomPercent:_,headerTopPercent:p,homeBarBottomPercent:h,hasKnownDimensions:n}}function Ga(t){return to(t,{maxLength:cs,trimEdges:!0})}function Be(t){if(!t||typeof t!="object"||Array.isArray(t))return{};let e={};for(let[o,i]of Object.entries(t)){if(!/^(?:0|[1-9]\d?)$/.test(o))continue;let s=Number(o);if(!Number.isInteger(s)||s<0||s>=D)continue;let r=Ga(i);r&&(e[String(s)]=r)}return e}function Y(t,e,o,i,s=1,r=1){let n={kind:t.kind,target:t.target,action:t.action,label:t.label,icon:t.icon,confirm:t.confirm,badge_style:t.badge_style??"",accent:t.accent??"",page:U(e,0,D-1),col:U(o,0,W-1),row:U(i,0,j-1)},a=U(s,1,W),l=U(r,1,j);return a>1&&(n.col_span=a),l>1&&(n.row_span=l),n}function pe(t,e,o){let i=U(e,2,W),s=U(o,1,j),r=new Map,n=new Array(t.length).fill(null),a=[];for(let d=0;d<t.length;d+=1){let m=t[d];if(!m)continue;let p=no(m.col_span,W),h=no(m.row_span,j),g=Math.min(p,i),_=Math.min(h,s);if(br(m)){let{page:f,col:w,row:v}=m;if(w+g<=i&&v+_<=s){let S=Ye(w,v,g,_,i),k=r.get(f)??0;if((k&S)===0){r.set(f,k|S),n[d]={index:d,item:m,page:f,col:w,row:v,colSpan:g,rowSpan:_,reflowed:g!==p||_!==h};continue}}}a.push(d)}for(let d of a){let m=t[d];if(!m)continue;let p=br(m),h=no(m.col_span,W),g=no(m.row_span,j),_=Math.min(h,i),f=Math.min(g,s),w=_!==h||f!==g,v=!1;for(let x=0;x<D&&!v;x+=1){let S=r.get(x)??0;for(let k=0;k<=s-f&&!v;k+=1)for(let A=0;A<=i-_&&!v;A+=1){let E=Ye(A,k,_,f,i);if((S&E)===0){r.set(x,S|E);let V=p&&(x!==m.page||A!==m.col||k!==m.row);n[d]={index:d,item:m,page:x,col:A,row:k,colSpan:_,rowSpan:f,reflowed:V||w},v=!0}}}if(!v){let x=D-1;n[d]={index:d,item:m,page:x,col:0,row:0,colSpan:_,rowSpan:f,reflowed:!0}}}let l=n.filter(d=>d!==null),c=0,u=!1;for(let d of l)d.page>c&&(c=d.page),d.reflowed&&(u=!0);return{cols:i,rows:s,tiles:l,pageCount:l.length===0?1:c+1,hasReflow:u}}function Xe(t,e,o,i,s,r,n,a,l){if(!Number.isInteger(o)||o<0||o>=D||!Number.isInteger(i)||!Number.isInteger(s)||!Number.isInteger(r)||!Number.isInteger(n)||i<0||s<0||r<1||n<1||i+r>a||s+n>l)return!1;let c=0;for(let d of t.tiles)d.index===e||d.page!==o||(c|=Ye(d.col,d.row,d.colSpan,d.rowSpan,a));let u=Ye(i,s,r,n,a);return(c&u)===0}function ao(t,e){let o=t.map(i=>({...i}));for(let i of e.tiles){let s=o[i.index];s&&(o[i.index]=Y(s,i.page,i.col,i.row,i.colSpan,i.rowSpan))}return o}function lu(t,e,o,i,s,r,n,a){let l=e.tiles.find(u=>u.index===o);if(!l||!Number.isInteger(i)||i<0||i>=D||!Number.isInteger(s)||!Number.isInteger(r)||s<0||r<0||s+l.colSpan>n||r+l.rowSpan>a||i===l.page&&s===l.col&&r===l.row)return null;let c=e.tiles.filter(u=>u.index!==o&&u.page===i&&wr(s,r,l.colSpan,l.rowSpan,u.col,u.row,u.colSpan,u.rowSpan));if(c.length===0){let u=ao(t,e),d=u[o];return d?(u[o]=Y(d,i,s,r,l.colSpan,l.rowSpan),u):null}if(c.length===1){let u=c[0];if(l.col+u.colSpan>n||l.row+u.rowSpan>a||l.page===i&&wr(s,r,l.colSpan,l.rowSpan,l.col,l.row,u.colSpan,u.rowSpan))return null;let d=0;for(let _ of e.tiles)_.index===o||_.index===u.index||_.page!==l.page||(d|=Ye(_.col,_.row,_.colSpan,_.rowSpan,n));let m=Ye(l.col,l.row,u.colSpan,u.rowSpan,n);if((d&m)!==0)return null;let p=ao(t,e),h=p[o],g=p[u.index];return!h||!g?null:(p[o]=Y(h,i,s,r,l.colSpan,l.rowSpan),p[u.index]=Y(g,l.page,l.col,l.row,u.colSpan,u.rowSpan),p)}return null}function du(t,e,o,i,s,r,n){let a=e.tiles.find(m=>m.index===o);if(!a||!Number.isInteger(i)||!Number.isInteger(s)||i<1||i>r||s<1||s>n||i===a.colSpan&&s===a.rowSpan)return null;let l=null,c=null;if(Xe(e,o,a.page,a.col,a.row,i,s,r,n))l=a.col,c=a.row;else{let m=Math.min(a.col,r-i),p=Math.min(a.row,n-s);Xe(e,o,a.page,m,p,i,s,r,n)&&(l=m,c=p)}if(l===null||c===null)return null;let u=ao(t,e),d=u[o];return d?(u[o]=Y(d,a.page,l,c,i,s),u):null}function lo(t,e,o,i,s,r,n=-1){let a=U(s,2,W),l=U(r,1,j),c=U(o,1,a),u=U(i,1,l),d=U(e,0,D-1),m=p=>{for(let h=0;h<=l-u;h+=1)for(let g=0;g<=a-c;g+=1)if(Xe(t,n,p,g,h,c,u,a,l))return{page:p,col:g,row:h};return null};for(let p=d;p<D;p+=1){let h=m(p);if(h)return h}for(let p=0;p<d;p+=1){let h=m(p);if(h)return h}return{page:Math.min(D-1,Math.max(0,t.pageCount)),col:0,row:0}}function kr(t,e,o,i,s){let r=U(o,0,D-1),n=pe(t,i,s),a=[];for(let u of n.tiles){if(u.page===r)continue;let d=u.item;if(u.item.kind==="page"){let p=Number(u.item.target);if(Number.isInteger(p)){if(p===r)continue;p>r&&(d={...u.item,target:String(p-1)})}}let m=u.page>r?u.page-1:u.page;a.push(Y(d,m,u.col,u.row,u.colSpan,u.rowSpan))}let l=Be(e),c={};for(let[u,d]of Object.entries(l)){let m=Number(u);if(m===r)continue;let p=m>r?m-1:m;c[String(p)]=d}return{items:a,pageTitles:c}}function xr(t,e,o,i,s,r){if(!Number.isInteger(o)||!Number.isInteger(i)||o===i||o<0||o>=D||i<0||i>=D)return null;let n=d=>d===o?i:o<i&&d>o&&d<=i?d-1:o>i&&d>=i&&d<o?d+1:d,a=pe(t,s,r),l=[];for(let d of a.tiles){let m=d.item;if(d.item.kind==="page"){let h=Number(d.item.target);Number.isInteger(h)&&h>=0&&h<D&&(m={...d.item,target:String(n(h))})}let p=n(d.page);l.push(Y(m,p,d.col,d.row,d.colSpan,d.rowSpan))}let c=Be(e),u={};for(let[d,m]of Object.entries(c)){let p=Number(d);u[String(n(p))]=m}return{items:l,pageTitles:u}}function Cr(t,e,o,i){if(!Number.isInteger(e)||e<0||e>=t.length||t.length>=ht)return null;let s=pe(t,o,i),r=s.tiles.find(c=>c.index===e);if(!r)return null;let n=lo(s,r.page,r.colSpan,r.rowSpan,o,i),a=ao(t,s),l=Y(r.item,n.page,n.col,n.row,r.colSpan,r.rowSpan);return a.push(l),{items:a,page:n.page,col:n.col,row:n.row}}function Ar(t,e,o){return pe(t,e,o).tiles.map(s=>Y(s.item,s.page,s.col,s.row,s.colSpan,s.rowSpan))}var Mr=new Set(Ve),Dr=new Set(Ke);function Tr(t,e){let o=new Set;for(let i of e)(i.group_tier==="behavior"||i.group_tier==="display"&&t.include_display||i.group_tier==="interface"&&t.include_interface)&&o.add(i.key);if(t.include_display)for(let i of Mr)o.add(i);if(t.include_interface)for(let i of Dr)o.add(i);return o}function Rr(t,e){return t===e?!0:Array.isArray(t)||t&&typeof t=="object"||Array.isArray(e)||e&&typeof e=="object"?JSON.stringify(t)===JSON.stringify(e):String(t)===String(e)}function Va(t,e){let o={...e};return e.home_screen_enabled===!1&&String(e.start_screen??t.start_screen??"Home")==="Home"&&(o.start_screen="Time App"),e.native_ble_tracking===!0&&!("ble_auto_switch"in e)&&t.native_ble_tracking===!1&&(o.ble_auto_switch=!0),o}function kt(t,e){if(!e||Object.keys(e).length===0)return{};let o=t.config||{},i=Va(o,e),s=t.device_groups||[],r=t.device_prefs||[],n=new Set(r.map(a=>a.key));if("device_group"in e){let a=String(e.device_group||"custom").trim()||"custom";if(i.device_group=a,a!=="custom"){let l=s.find(c=>c.id===a);if(l?.device_config){let c=Tr(l,r);for(let[u,d]of Object.entries(l.device_config))u in e||d===void 0||d===null||c.has(u)&&(Mr.has(u)||Dr.has(u)||n.has(u))&&(i[u]=d)}}}else{let a=String(o.device_group||"custom").trim()||"custom";if(a!=="custom"){let l=s.find(c=>c.id===a);if(l?.device_config){let c=Tr(l,r);for(let[u,d]of Object.entries(i))if(!he.has(u)&&c.has(u)&&l.device_config[u]!==void 0&&!Rr(l.device_config[u],d)){i.device_group="custom";break}}}}return i}function co(t,e){if(!Array.isArray(t.system_devices)||e.size===0)return;let o=t.device_groups||[],i=!1,s=t.system_devices.map(r=>{let n=e.get(r.subentry_id);if(!n||Object.keys(n).length===0)return r;let a;if("device_group"in n)a=String(n.device_group||"custom").trim()||"custom";else if(r.subentry_id===t.subentry_id){let u=kt(t,n);"device_group"in u&&(a=String(u.device_group||"custom").trim()||"custom")}else{let u=String(r.device_group||"custom").trim()||"custom";if(u!=="custom"){let d=o.find(m=>m.id===u);if(d?.device_config){for(let[m,p]of Object.entries(n))if(!he.has(m)&&d.device_config[m]!==void 0&&!Rr(d.device_config[m],p)){a="custom";break}}}}let l="device_remote_group"in n;if(a===void 0&&!l)return r;i=!0;let c=a!==void 0?a==="custom"?"Custom":o.find(u=>u.id===a)?.name||a:r.device_group_name;return{...r,...a!==void 0?{device_group:a,device_group_name:c}:{},...l?{device_remote_group:String(n.device_remote_group||"area_auto")}:{}}});i&&(t.system_devices=s)}function Ne(t,e,o=!1){if(!e||Object.keys(e).length===0)return{};let i=o?{...e}:kt(t,e);if(t.config={...t.config,...i},("device_group"in i||"device_remote_group"in i)&&t.subentry_id&&co(t,new Map([[t.subentry_id,i]])),t.device_prefs){let s=!1,r=t.device_prefs.map(n=>n.key in i?(s=!0,{...n,value:i[n.key]}):n);s&&(t.device_prefs=r)}if("volume_step_size"in i&&t.speaker_volume){let s=Number(i.volume_step_size);Number.isFinite(s)&&s>0&&(t.speaker_volume={...t.speaker_volume,step:s})}return i}function uo(t,e,o){let i=t.esphome?.sections,s=t.speaker_volume?.entity_id===e;return!i&&!s?t:{...t,...s&&t.speaker_volume?{speaker_volume:{...t.speaker_volume,state:o}}:{},...i?{esphome:{...t.esphome,sections:i.map(r=>({...r,items:(r.items||[]).map(n=>n.entity_id===e?{...n,state:o}:n)}))}}:{}}}function Pr(t,e,o){if(!o)return t;let i=`${o}:${t.entity_id}`,s=e.get(i);if(!s)return t;let r=String(t.state??""),n=r!==""&&s.state!==""&&Number.isFinite(Number(r))&&Number.isFinite(Number(s.state))&&Number(r)===Number(s.state);return s.inFlightCount===0&&(r===s.state||n)?(e.delete(i),t):(s.serverState=r,{...t,state:s.state})}function xt(t,e){let o=Date.now();for(let[r,n]of e.entries())n.inFlightCount===0&&n.expires<=o&&e.delete(r);if(e.size===0)return;let i=String(t.subentry_id||"");t.speaker_volume&&(t.speaker_volume=Pr(t.speaker_volume,e,i));let s=t?.esphome?.sections;!s||e.size===0||(t.esphome={...t.esphome,sections:s.map(r=>({...r,items:(r.items||[]).map(n=>Pr(n,e,i))}))})}function po(t,e,o){if(!e.system_config)return;let i=!1,s={...e.system_config};for(let r of io){let n=t.pendingBlankListSlots[r]||0;if(n<=0)continue;let a=J[r],l=Array.isArray(s[r])?s[r]:[],{uiList:c,clampedBlankCount:u}=so(l,n,a,o?.[r]);t.pendingBlankListSlots[r]=u,s[r]=c,i=!0}i&&(e.system_config=s)}function ye(t,e,o){t.state?.system_config&&(t.state={...t.state,system_config:{...t.state.system_config,[e]:o}},t.host.requestUpdate())}function Lr(t,e){let o=t.state?.system_config?.camera_configs;if(!o||typeof o!="object")return;let i=new Set(e),s=!1,r={};for(let[n,a]of Object.entries(o))i.has(n)?r[n]=a:s=!0;s&&t.entity.stageSystemSetting("camera_configs",r)}function Br(t,e,o,i){let s=J[e],r=[...t.state?.system_config?.[e]||[]];if(o<0||o>=r.length)return;let n=ee(r,s),a=[...r];a[o]=String(i||"").trim();let l=new Set,c=[];for(let m of a){let p=String(m||"").trim();if(p?l.has(p)||(l.add(p),c.push(p)):c.push(""),c.length>=s)break}let u=c.filter(Boolean);t.pendingBlankListSlots[e]=c.length-u.length,n.length!==u.length||n.some((m,p)=>m!==u[p])?(t.entity.stageSystemSetting(e,u),e==="camera_entities"&&Lr(t,u),t.pendingBlankListSlots[e]>0&&ye(t,e,c)):ye(t,e,c)}function Nr(t,e,o="",i=J[e]){let s=Math.min(i,J[e]),r=[...t.state?.system_config?.[e]||[]];if(r.length>=s){t.showToast(t.t("lists.max_entries_reached",{cap:s}),!0);return}let n=String(o||"").trim();if(!n){r.push(""),t.pendingBlankListSlots[e]=r.filter(c=>!String(c||"").trim()).length,ye(t,e,r);return}let a=ee([...r,n],s),l=Math.max(0,Math.min(t.pendingBlankListSlots[e]||0,s-a.length));t.pendingBlankListSlots[e]=l,t.entity.stageSystemSetting(e,a),l>0&&ye(t,e,[...a,...Array(l).fill("")])}function Ur(t,e,o){let i=J[e],s=[...t.state?.system_config?.[e]||[]];if(o<0||o>=s.length)return;let[r]=s.splice(o,1),n=!String(r||"").trim();if(t.pendingBlankListSlots[e]=s.filter(l=>!String(l||"").trim()).length,n){ye(t,e,s);return}let a=ee(s,i);if(t.entity.stageSystemSetting(e,a),e==="camera_entities"&&Lr(t,a),t.pendingBlankListSlots[e]>0){let{uiList:l,clampedBlankCount:c}=so(a,t.pendingBlankListSlots[e],i,s);t.pendingBlankListSlots[e]=c,ye(t,e,l)}}function yi(t,e,o,i){let s=J[e],r=[...t.state?.system_config?.[e]||[]];if(o<0||o>=r.length||i<0||i>=r.length||o===i)return;let n=ee(r,s),[a]=r.splice(o,1);if(a===void 0)return;r.splice(i,0,a);let l=ee(r,s);t.pendingBlankListSlots[e]=r.filter(u=>!String(u||"").trim()).length,n.length!==l.length||n.some((u,d)=>u!==l[d])?(t.entity.stageSystemSetting(e,l),t.pendingBlankListSlots[e]>0&&ye(t,e,r)):ye(t,e,r)}function Ka(t){let e=[],o=new Set;for(let i of t?.ma_speakers||[])i.id&&!o.has(i.id)&&(o.add(i.id),e.push(i));for(let i of t?.remotes||[])i.id&&!o.has(i.id)&&(o.add(i.id),e.push(i));return e}var Ir=T.volume_overrides_max,Er=T.remote_groups_max,Or=T.remote_group_remotes_max,oe=C.cameras_max_records;function zr(t){let e=[...t.state?.system_config?.volume_overrides||[]];if(e.length>=Ir){t.showToast(t.t("lists.max_entries_reached",{cap:Ir}),!0);return}let o=Ka(t.state?.catalog),i=t.state?.catalog?.volume_targets||t.state?.catalog?.remotes||[];e.push({speaker:o[0]?.id||"",target:i[0]?.id||o[0]?.id||""}),t.entity.stageSystemSetting("volume_overrides",e)}function Fr(t,e,o,i){let s=(t.state?.system_config?.volume_overrides||[]).map(n=>({...n})),r=s[e];r&&(r[o]=i,t.entity.stageSystemSetting("volume_overrides",s))}function $r(t,e){let o=[...t.state?.system_config?.volume_overrides||[]];o.splice(e,1),t.entity.stageSystemSetting("volume_overrides",o)}function Hr(t){let e=(t.state?.system_config?.remote_groups||[]).map(i=>({...i,remotes:[...i.remotes||[]]}));if(e.length>=Er){t.showToast(t.t("lists.max_entries_reached",{cap:Er}),!0);return}let o=`group_${Date.now().toString(36)}`;e.push({id:o,name:"New remote group",area_id:"",remotes:[]}),t.entity.stageSystemSetting("remote_groups",e)}function qr(t,e,o,i){let s=(t.state?.system_config?.remote_groups||[]).map(r=>r.id===e?{...r,[o]:i}:{...r,remotes:[...r.remotes||[]]});t.entity.stageSystemSetting("remote_groups",s)}function Gr(t,e,o){let i=!1,s=(t.state?.system_config?.remote_groups||[]).map(r=>{if(r.id!==e)return{...r,remotes:[...r.remotes||[]]};let n=[...r.remotes||[]],a=n.indexOf(o);return a>=0?n.splice(a,1):n.length>=Or?i=!0:n.push(o),{...r,remotes:n}});if(i){t.showToast(t.t("lists.max_entries_reached",{cap:Or}),!0);return}t.entity.stageSystemSetting("remote_groups",s)}function Vr(t,e){let o=(t.state?.system_config?.remote_groups||[]).filter(i=>i.id!==e);t.entity.stageSystemSetting("remote_groups",o)}function Ct(t){let e=[];for(let o of t.state?.system_config?.broadcast_speakers||[]){let i=String(o||"").trim();i&&!e.includes(i)&&e.push(i)}return e}function mo(t){let e=Ct(t);if(e.length===0)return[];let o=t.state?.config?.broadcast_speaker_entities;if(!Array.isArray(o)||o.length===0)return[...e];let i=[];for(let s of o){let r=String(s||"").trim();r&&e.includes(r)&&!i.includes(r)&&i.push(r)}return i.length>0?i:[...e]}function Kr(t,e,o){let i=String(e||"").trim(),s=Ct(t);if(!i||!s.includes(i))return;let r=mo(t),a=r.indexOf(i)>=0,l=o!==void 0?!!o:!a;if(l===a)return;let c;if(l)c=[...r,i];else{if(r.length<=1){t.showToast(t.t("common.keep_one_enabled",{noun:t.t("common.noun_speaker")}),!0);return}c=r.filter(d=>d!==i)}let u=c.length===s.length&&c.every((d,m)=>d===s[m]);t.entity.stageDeviceSetting("broadcast_speaker_entities",u?[]:c)}function Wr(t,e,o){let i=Ct(t),s=mo(t);if(e<0||o<0||e>=s.length||o>=s.length||e===o)return;let r=[...s],[n]=r.splice(e,1);if(n===void 0)return;r.splice(o,0,n);let a=r.length===i.length&&r.every((l,c)=>l===i[c]);t.entity.stageDeviceSetting("broadcast_speaker_entities",a?[]:r)}function At(t){let e=[];for(let o of t.state?.system_config?.camera_entities||[]){let i=String(o||"").trim();i&&!e.includes(i)&&e.push(i)}return e}function me(t){let e=At(t);if(e.length===0)return[];let o=t.state?.config?.camera_visible_entities;if(!Array.isArray(o)||o.length===0)return e.slice(0,oe);let i=[];for(let s of o){let r=String(s||"").trim();if(r&&e.includes(r)&&!i.includes(r)&&(i.push(r),i.length>=oe))break}return i.length>0?i:e.slice(0,oe)}function jr(t,e,o){let i=String(e||"").trim(),s=At(t);if(!i||!s.includes(i))return;let r=me(t),a=r.indexOf(i)>=0,l=o!==void 0?!!o:!a;if(l===a)return;let c;if(l){if(r.length>=oe){t.showToast(t.t("lists.max_entries_reached",{cap:oe}),!0);return}c=[...r,i]}else{if(r.length<=1){t.showToast(t.t("common.keep_one_enabled",{noun:t.t("common.noun_camera")}),!0);return}c=r.filter(d=>d!==i)}let u=s.length<=oe&&c.length===s.length&&c.every((d,m)=>d===s[m]);if(t.entity.stageDeviceSetting("camera_visible_entities",u?[]:c),!l){let d=Array.isArray(t.state?.config?.camera_carousel_entities)?t.state.config.camera_carousel_entities.map(h=>String(h||"").trim()).filter(Boolean):[];if(d.length>0&&d.includes(i)){let h=d.filter(_=>c.includes(_)),g=h.length===c.length&&h.every((_,f)=>_===c[f]);t.entity.stageDeviceSetting("camera_carousel_entities",h.length===0||g?[]:h)}bi(t)===i&&wi(t,""),String(t.state?.config?.screensaver_camera_entity||"").trim()===i&&t.entity.stageDeviceSetting("screensaver_camera_entity","");let p=Array.isArray(t.state?.config?.screensaver_camera_grid_entities)?t.state.config.screensaver_camera_grid_entities.map(h=>String(h||"").trim()).filter(Boolean):[];if(p.length>0&&p.includes(i)){let h=p.filter(g=>c.includes(g));t.entity.stageDeviceSetting("screensaver_camera_grid_entities",h)}}}function Yr(t,e,o){let i=At(t),s=me(t);if(e<0||o<0||e>=s.length||o>=s.length||e===o)return;let r=[...s],[n]=r.splice(e,1);if(n===void 0)return;r.splice(o,0,n);let a=i.length<=oe&&r.length===i.length&&r.every((l,c)=>l===i[c]);t.entity.stageDeviceSetting("camera_visible_entities",a?[]:r)}function ho(t){let e=me(t);if(e.length===0)return[];let o=t.state?.config?.camera_carousel_entities;if(!Array.isArray(o)||o.length===0)return[...e];let i=[];for(let s of o){let r=String(s||"").trim();if(r&&e.includes(r)&&!i.includes(r)&&(i.push(r),i.length>=oe))break}return i.length>0?i:[...e]}function Xr(t,e,o){let i=String(e||"").trim(),s=me(t);if(!i||!s.includes(i))return;let r=ho(t),a=r.indexOf(i)>=0,l=o!==void 0?!!o:!a;if(l===a)return;let c;if(l){if(r.length>=oe){t.showToast(t.t("lists.max_entries_reached",{cap:oe}),!0);return}c=[...r,i]}else{if(r.length<=1){t.showToast(t.t("common.keep_one_enabled",{noun:t.t("common.noun_camera")}),!0);return}c=r.filter(d=>d!==i)}let u=c.length===s.length&&c.every((d,m)=>d===s[m]);t.entity.stageDeviceSetting("camera_carousel_entities",u?[]:c)}function Zr(t,e,o){let i=me(t),s=ho(t);if(e<0||o<0||e>=s.length||o>=s.length||e===o)return;let r=[...s],[n]=r.splice(e,1);if(n===void 0)return;r.splice(o,0,n);let a=r.length===i.length&&r.every((l,c)=>l===i[c]);t.entity.stageDeviceSetting("camera_carousel_entities",a?[]:r)}function bi(t){let e=me(t),o=String(t.state?.config?.camera_pinned_entity||"").trim();return o&&e.includes(o)?o:""}function wi(t,e){let o=String(e||"").trim(),i=me(t),s=o&&i.includes(o)?o:"";if(t.entity.stageDeviceSetting("camera_pinned_entity",s),!s){let r=t.entity.getPref("camera_default_view")?.value,n=t.state?.config?.camera_default_view;String(r??n??"Grid").trim()==="Pinned"&&t.entity.stageDeviceSetting("camera_default_view","Grid")}}var Qr=15;function Jr(t){return t.kind==="uploaded"||t.source_kind==="upload"||t.source_kind==="media_import"||!!t.deletable}function wu(t){return t.kind==="dynamic_preset"||t.source_kind==="dynamic_preset"}function en(t){return String(t||"").replace(/^.*[\\/]/,"").replace(/\.[^.]+$/,"").replace(/[_-]+/g," ").trim()||"Photo"}function Su(t,e){return!e||e===O?t.t("photos.filter_all"):e===us?t.t("photos.filter_defaults"):e===ps?t.t("photos.filter_my_photos"):e===ms?t.t("photos.filter_uncategorized"):(t.state?.photo_collections||[]).find(i=>i.id===e)?.name||e}function Mt(t){let e=typeof URL<"u"&&typeof URL.revokeObjectURL=="function";for(let o of t)if(o.objectUrl&&e)try{URL.revokeObjectURL(o.objectUrl)}catch{}}function tn(t){Mt(t)}var Wa=0,Ze=null,Pt=0,Si=0,Tt=0;function Ue(t,e){for(let o of e)o?.id&&t.photoKnownMetaCache.set(o.id,o)}async function Qe(t,e=!1){if(!t.ws.hass||t.studioRevMismatch)return;let o=t.photosFilterCollection||O,i=t.photosSearch.trim(),s=Math.max(1,t.photosPage||1),r=t.state?.wallpaper_token??0,n=`${o}|${i}|${s}|${r}`;if(!e&&t.photosPageQueryKey===n&&t.photosPageData)return;let a=++Si;t.photosPageQueryKey=n,t.photosPageLoading=!0,t.photosPageError="",t.host.requestUpdate();try{let l=await t.ws.browsePhotoLibrary({page:s,pageSize:gt,collection:o,query:i,excludeDynamic:!1});if(a!==Si||t.host.isConnected===!1)return;Ue(t,l.items||[]),t.photosPageData=l,t.photosPage=l.page||1,t.photosPageLoading=!1,t.photosPageError="",t.photosPageQueryKey=`${o}|${i}|${l.page||1}|${l.wallpaper_token??r}`,t.state&&l.counts&&(t.state={...t.state,photo_library_counts:l.counts,wallpaper_token:l.wallpaper_token??t.state.wallpaper_token})}catch(l){if(a!==Si||t.host.isConnected===!1||(t.photosPageLoading=!1,b(l)||t.studioRevMismatch))return;t.photosPageError=y(l,t.t("shell.load_failed"))}t.host.requestUpdate()}async function ki(t,e=!1){let o=t.photoPickerModal;if(!o.open||!t.ws.hass||t.studioRevMismatch)return;let i=o.target==="screensaver"||o.target==="group_screensaver"||o.target==="batch_screensaver",s=++Tt;t.photoPickerModal={...o,loading:!0,error:""},t.host.requestUpdate();try{if(o.mode==="collection"){let r=await t.ws.browsePhotoLibrary({page:1,pageSize:5,collection:o.collectionId||O,excludeDynamic:i});if(s!==Tt||!t.photoPickerModal.open)return;Ue(t,r.items||[]),t.photoPickerModal={...t.photoPickerModal,loading:!1,error:"",collectionPreviewItems:r.items||[],collectionPreviewTotal:r.total??0,counts:r.counts||t.photoPickerModal.counts}}else{let r=await t.ws.browsePhotoLibrary({page:Math.max(1,o.page||1),pageSize:gt,collection:o.filterCollection||O,query:o.search.trim(),excludeDynamic:i});if(s!==Tt||!t.photoPickerModal.open)return;Ue(t,r.items||[]),t.photoPickerModal={...t.photoPickerModal,loading:!1,error:"",items:r.items||[],page:r.page||1,total:r.total??0,totalPages:r.total_pages||1,counts:r.counts||t.photoPickerModal.counts}}}catch(r){if(s!==Tt||!t.photoPickerModal.open||b(r)||t.studioRevMismatch)return;t.photoPickerModal={...t.photoPickerModal,loading:!1,error:y(r,t.t("shell.load_failed"))}}t.host.requestUpdate()}async function on(t,e){if(!t.ws.hass||t.studioRevMismatch)return;let o=Array.from(new Set(e.map(i=>String(i||"").trim()).filter(i=>!!i&&!t.photoKnownMetaCache.has(i))));if(o.length!==0)try{let i=await t.ws.browsePhotoLibrary({ids:o.slice(0,gt),pageSize:gt});if(t.host.isConnected===!1)return;Ue(t,i.items||[]),t.host.requestUpdate()}catch{}}function sn(){Ze&&(Ze.abort(),Ze=null)}function rn(){Pt+=1}function nn(t,e){t.modalError="",Mt(t.photoUploadModal.files);let o=e?.defaultCollectionId??(t.photosFilterCollection.startsWith("col_")?t.photosFilterCollection:"");t.photoUploadModal={...Le(),open:!0,collectionId:o,onComplete:e?.onComplete??null,onCancel:e?.onCancel??null},t.host.requestUpdate()}function an(t){if(t.photoUploadModal.uploading||t.photoUploadModal.creatingCollection)return;let e=t.photoUploadModal.onCancel;t.modalError="",Mt(t.photoUploadModal.files),t.photoUploadModal=Le(),e&&e(),t.host.requestUpdate()}function ln(t,e){let o=Array.from(e||[]);if(!o.length)return;let i=[...t.photoUploadModal.files];for(let r of o){if(!r)continue;if(r.size>Yt){t.showToast(t.t("photo_upload.file_too_large",{name:r.name||"image"}),!0);continue}let n=`staged_${++Wa}`,a=typeof URL<"u"&&typeof URL.createObjectURL=="function"?URL.createObjectURL(r):"";i.push({id:n,file:r,name:en(r.name),crop:{...oo},objectUrl:a,width:0,height:0})}let s=t.photoUploadModal.files.length===0&&i.length>0?0:Math.min(t.photoUploadModal.activeIndex,Math.max(0,i.length-1));t.photoUploadModal={...t.photoUploadModal,files:i,activeIndex:s,draggingFiles:!1},t.host.requestUpdate()}function dn(t,e){let o=t.photoUploadModal.files;if(e<0||e>=o.length||t.photoUploadModal.uploading)return;let i=o[e];i&&Mt([i]);let s=o.filter((a,l)=>l!==e),r=t.photoUploadModal.activeIndex,n=e<r?Math.max(0,r-1):Math.min(r,Math.max(0,s.length-1));t.photoUploadModal={...t.photoUploadModal,files:s,activeIndex:n},t.host.requestUpdate()}async function cn(t){let e=t.photoUploadModal;if(e.uploading||e.creatingCollection||e.files.length===0)return;if(e.newCollectionOpen&&e.newCollectionName.trim()){if(!await Ci(t))return;e=t.photoUploadModal}t.photoUploadModal={...e,uploading:!0,currentIndex:0,totalCount:e.files.length,currentPercent:0},t.host.requestUpdate();let o=[],i=e.collectionId||"",s=e.onComplete,r=typeof AbortController<"u"?new AbortController:null;Ze=r;try{let n=0;for(;t.photoUploadModal.files.length>0;){let a=t.photoUploadModal.files[0];if(!a)break;t.photoUploadModal={...t.photoUploadModal,currentIndex:n+1,currentPercent:0},t.host.requestUpdate();let l=await t.ws.uploadWallpaperMultipart({file:a.file,name:a.name.trim()||en(a.file.name),crop:vt(a.crop),...i?{collectionId:i}:{},...r?.signal?{signal:r.signal}:{},onProgress:d=>{d!==t.photoUploadModal.currentPercent&&(t.photoUploadModal={...t.photoUploadModal,currentPercent:d},t.host.requestUpdate())}});n+=1;let c=l.photo_id||l.id||l.photo?.id||"";c&&o.push(c),Mt([a]);let u=t.photoUploadModal.files.slice(1);if(t.photoUploadModal={...t.photoUploadModal,files:u,activeIndex:Math.min(t.photoUploadModal.activeIndex,Math.max(0,u.length-1))},l.photo&&Ue(t,[l.photo]),t.state&&(l.photo_collections||l.wallpaper_token)){let d=l.photo_collections??t.state.photo_collections,m=l.wallpaper_token?Number(l.wallpaper_token):NaN;t.state={...t.state,...d!==void 0?{photo_collections:d}:{},...Number.isFinite(m)?{wallpaper_token:m}:{}}}}t.modalError="",t.photoUploadModal=Le(),t.host.requestUpdate(),t.showToast(o.length===1?t.t("photo_upload.uploaded_one_toast"):t.t("photo_upload.uploaded_many_toast",{count:o.length})),t.currentScope==="system"&&t.currentViewId==="photos"&&Qe(t,!0),s&&s(o)}catch(n){if(r?.signal.aborted&&!t.host.isConnected)return;if(b(n)||t.studioRevMismatch){t.photoUploadModal={...t.photoUploadModal,uploading:!1},t.host.requestUpdate();return}t.photoUploadModal={...t.photoUploadModal,uploading:!1},t.host.requestUpdate(),t.showToast(y(n,t.t("photo_upload.upload_failed")),!0)}finally{Ze===r&&(Ze=null)}}function un(t,e){t.modalError="",Ue(t,[e]),t.photoEditModal={open:!0,photoId:e.id,photo:e,name:e.name||e.id,crop:vt(e.crop),collections:[...e.collections||[]],previewAspect:"square",busy:!1},t.host.requestUpdate()}function pn(t){t.photoEditModal.busy||(t.modalError="",t.photoEditModal=de(),t.host.requestUpdate())}async function mn(t){let e=t.photoEditModal;if(!e.open||!e.photoId||e.busy)return;let o=e.photo??t.photoKnownMetaCache.get(e.photoId)??null,i=o?Jr(o):e.photoId.startsWith("photo:");t.photoEditModal={...e,busy:!0},t.host.requestUpdate();try{let s={photo_id:e.photoId,collections:[...e.collections]};if(i){let n=e.name.trim();n&&(s.name=n),s.crop=vt(e.crop)}let r=await t.ws.runSystemCommand("update_photo_metadata",s,t.activeSubentryId||null);r?.photo&&Ue(t,[r.photo]),t.photoEditModal=de(),r?t.ingestPayload(r,!1):t.host.requestUpdate(),t.currentScope==="system"&&t.currentViewId==="photos"&&Qe(t,!0),t.showToast(t.t("photos.updated_photo_toast"))}catch(s){if(t.photoEditModal={...t.photoEditModal,busy:!1},t.host.requestUpdate(),b(s)||t.studioRevMismatch)return;t.showToast(y(s,t.t("photos.update_photo_failed")),!0)}}async function xi(t,e){let o=String(e||"").trim();return o?await t.runGuardedCommand("create_photo_collection",async()=>{try{let s=await t.ws.runSystemCommand("create_photo_collection",{name:o},t.activeSubentryId||null);return t.photosNewCollectionOpen=!1,t.photosNewCollectionName="",s&&t.ingestPayload(s,!1),t.showToast(t.t("photos.created_collection_toast",{name:o})),String(s?.collection?.id||"").trim()||null}catch(s){return b(s)||t.studioRevMismatch||t.showToast(y(s,t.t("photos.create_collection_failed")),!0),null}})??null:null}async function Ci(t){let e=t.photoUploadModal,o=e.newCollectionName.trim();if(!e.open||e.uploading||e.creatingCollection||!o)return null;t.photoUploadModal={...e,creatingCollection:!0},t.host.requestUpdate();let i=await xi(t,o);return i?t.photoUploadModal={...t.photoUploadModal,collectionId:i,newCollectionOpen:!1,newCollectionName:"",creatingCollection:!1}:t.photoUploadModal={...t.photoUploadModal,creatingCollection:!1},t.host.requestUpdate(),i}async function hn(t,e,o){let i=String(e||"").trim(),s=String(o||"").trim();!i||!s||await t.runGuardedCommand(`rename_photo_collection:${i}`,async()=>{try{let r=await t.ws.runSystemCommand("rename_photo_collection",{collection_id:i,name:s},t.activeSubentryId||null);t.photosRenamingCollectionId="",t.photosRenamingCollectionName="",r&&t.ingestPayload(r,!1),t.showToast(t.t("photos.renamed_collection_toast",{name:s}))}catch(r){if(b(r)||t.studioRevMismatch)return;t.showToast(y(r,t.t("photos.rename_collection_failed")),!0)}})}function gn(t,e,o){let i=String(e||"").trim();i&&t.openConfirm({kind:"delete_collection",title:t.t("confirm.delete_collection.title",{name:o}),consequence:t.t("confirm.delete_collection.body"),confirmLabel:t.t("confirm.delete_collection.confirm"),danger:!0,onConfirm:async()=>{await t.runGuardedCommand(`delete_photo_collection:${i}`,async()=>{try{let s=await t.ws.runSystemCommand("delete_photo_collection",{collection_id:i},t.activeSubentryId||null);t.photosFilterCollection===i&&(t.photosFilterCollection=O,t.photosPage=1),t.photosBulkTargetCollectionId===i&&(t.photosBulkTargetCollectionId=""),s&&t.ingestPayload(s,!1),t.showToast(t.t("photos.deleted_collection_toast"))}catch(s){if(b(s)||t.studioRevMismatch)return;t.showToast(y(s,t.t("photos.delete_collection_failed")),!0)}})}})}async function Ai(t,e){let o=String(e||"").trim();o&&await t.runGuardedCommand(`delete_photo:${o}`,async()=>{try{let i=await t.ws.runSystemCommand("delete_photo",{photo_id:o},t.activeSubentryId||null);t.photoKnownMetaCache.delete(o),t.photosSelectedIds.delete(o),t.photoEditModal.open&&t.photoEditModal.photoId===o&&(t.photoEditModal=de()),i&&t.ingestPayload(i,!1),t.currentScope==="system"&&t.currentViewId==="photos"&&Qe(t,!0),t.showToast(t.t("photos.deleted_photo_toast"))}catch(i){if(b(i)||t.studioRevMismatch)return;t.showToast(y(i,t.t("photos.delete_photo_failed")),!0)}})}function _n(t,e,o){let i=String(e||"").trim();if(!i)return;let s=String(o||i).trim();t.openConfirm({kind:"delete_photo",title:t.t("confirm.delete_photo.title",{name:s}),consequence:t.t("confirm.delete_photo.body"),confirmLabel:t.t("confirm.delete_photo.confirm"),danger:!0,onConfirm:async()=>{await Ai(t,i)}})}async function Ti(t,e){let o=Array.from(t.photosSelectedIds);if(o.length===0)return;let i={photo_ids:o};e.addCollection&&(i.add_collection=e.addCollection),e.removeCollection&&(i.remove_collection=e.removeCollection),e.deletePhotos&&(i.delete=!0),await t.runGuardedCommand("bulk_update_photos",async()=>{try{let s=await t.ws.runSystemCommand("bulk_update_photos",i,t.activeSubentryId||null);if(t.photosSelectedIds.clear(),e.deletePhotos&&(t.photosSelectMode=!1),s&&t.ingestPayload(s,!1),e.deletePhotos)for(let a of o)t.photoKnownMetaCache.delete(a);t.currentScope==="system"&&t.currentViewId==="photos"&&Qe(t,!0);let r=s?.bulk_result?.deleted_ids?.length??0,n=s?.bulk_result?.updated??o.length;if(e.deletePhotos){let a=r||o.length;t.showToast(a===1?t.t("photos.bulk_deleted_one_toast"):t.t("photos.bulk_deleted_many_toast",{count:a}))}else t.showToast(n===1?t.t("photos.bulk_updated_one_toast"):t.t("photos.bulk_updated_many_toast",{count:n}))}catch(s){if(b(s)||t.studioRevMismatch)return;t.showToast(y(s,t.t("photos.bulk_update_failed")),!0)}})}function fn(t){let e=Array.from(t.photosSelectedIds).filter(o=>{let i=t.photoKnownMetaCache.get(o);return i?Jr(i):o.startsWith("photo:")});e.length!==0&&t.openConfirm({kind:"bulk_delete_photos",title:t.t("confirm.delete_photos_bulk.title",{count:e.length}),consequence:t.t("confirm.delete_photos_bulk.body"),confirmLabel:t.t("confirm.delete_photos_bulk.confirm"),danger:!0,onConfirm:async()=>{t.photosSelectedIds.clear();for(let o of e)t.photosSelectedIds.add(o);await Ti(t,{deletePhotos:!0})}})}async function Pi(t,e,o){let i=++Pt;t.mediaImportModal={...t.mediaImportModal,loading:!0,error:"",selectedPaths:[],page:1},t.host.requestUpdate();try{let s=await t.ws.browseMediaFolder(e,o);if(i!==Pt||!t.mediaImportModal.open)return;let r=(s.subpath||"").split("/").filter(Boolean).pop()||s.root||"";t.mediaImportModal={...t.mediaImportModal,loading:!1,error:"",roots:s.roots||[],root:s.root||"",subpath:s.subpath||"",parentSubpath:s.parent_subpath??null,folders:s.folders||[],images:s.images||[],selectedPaths:[],page:1,newCollectionName:t.mediaImportModal.useNewFolderCollection?r:t.mediaImportModal.newCollectionName}}catch(s){if(i!==Pt||!t.mediaImportModal.open)return;t.mediaImportModal={...t.mediaImportModal,loading:!1,error:y(s,t.t("media_import.browse_failed"))}}t.host.requestUpdate()}function vn(t){t.modalError="";let e=t.photosFilterCollection.startsWith("col_")?t.photosFilterCollection:"";t.mediaImportModal={...ce(),open:!0,collectionId:e},t.host.requestUpdate(),Pi(t)}function yn(t){t.mediaImportModal.importing||(t.modalError="",Pt+=1,t.mediaImportProgress=null,t.mediaImportModal=ce(),t.host.requestUpdate())}async function bn(t){let e=t.mediaImportModal;if(e.importing||!e.root||e.selectedPaths.length===0)return;let o=[...e.selectedPaths],i=o.length;t.mediaImportModal={...e,importing:!0},t.mediaImportProgress={done:0,total:i},t.announcePolite(t.t("media_import.progress_batch",{done:0,total:i})),t.host.requestUpdate();let s=0,r=0,n=0,a=e.useNewFolderCollection?"":e.collectionId||"",l=e.useNewFolderCollection?e.newCollectionName.trim():"",c=null;try{for(let m=0;m<i;m+=Qr){let p=o.slice(m,m+Qr),h={root:e.root,paths:p,deduplicate:e.deduplicate};a?h.collection_id=a:l&&(h.new_collection_name=l);let g=await t.ws.runSystemCommand("import_media_photos",h,t.activeSubentryId||null);c=g;let _=g?.import_result;s+=_?.imported??p.length,r+=_?.skipped??0,n+=_?.failed?.length??0;let f=String(_?.collection_id||g?.collection?.id||"").trim();!a&&f&&(a=f);let w=Math.min(i,m+p.length);t.mediaImportProgress={done:w,total:i},w<i&&t.announcePolite(t.t("media_import.progress_batch",{done:w,total:i})),g?t.ingestPayload(g,!1):t.host.requestUpdate()}t.mediaImportProgress=null,t.mediaImportModal=ce(),c||t.host.requestUpdate();let u=r===1?t.t("media_import.skipped_suffix_one"):r>1?t.t("media_import.skipped_suffix_many",{count:r}):"",d=n>0?t.t("media_import.failed_suffix",{count:n}):"";t.showToast(s===1?t.t("media_import.summary_toast_one",{skippedSuffix:u,failedSuffix:d}):t.t("media_import.summary_toast_many",{imported:s,skippedSuffix:u,failedSuffix:d}))}catch(u){if(t.mediaImportProgress=null,t.mediaImportModal={...t.mediaImportModal,importing:!1},t.host.requestUpdate(),b(u)||t.studioRevMismatch)return;t.showToast(y(u,t.t("media_import.import_failed")),!0)}}async function Dt(t,e,o){let i=t.activeSubentryId;if(!i)return!1;let s={target:e.target,mode:e.mode};return e.sourceId!==void 0&&(s.source_id=e.sourceId),e.collectionId!==void 0&&(s.collection_id=e.collectionId),e.photoIds!==void 0&&(s.photo_ids=[...e.photoIds]),e.cycleMinutes!==void 0&&(s.cycle_minutes=e.cycleMinutes),e.shuffle!==void 0&&(s.shuffle=e.shuffle),t.entity.flushDeviceBucket(i),t.entity.enqueueDeviceTask(i,async()=>{try{let r={...s},n=t.getKnownDeviceConfigRev(i);n>0&&(r.expected_config_rev=n);let a=await t.ws.runDeviceCommand(i,"set_device_photo_pool",r);return t.host.isConnected===!1||(a&&a.subentry_id===i&&a.device_config_rev>0&&t.recordKnownDeviceConfigRev(i,a.device_config_rev),a&&t.activeSubentryId===i&&t.ingestPayload(a,!1),o?t.showToast(o):t.showSavedToast()),!0}catch(r){return b(r)||t.studioRevMismatch?!1:P(r)?(await t.refreshState(),t.showToast(t.t("sync.conflict_reloaded"),!0),!1):(t.showToast(y(r,t.t("photos.pool_update_failed")),!0),!1)}})}function wn(t,e,o){t.modalError="";let i=e==="group_wallpaper"||e==="group_screensaver",s=e==="batch_wallpaper"||e==="batch_screensaver",r=e==="screensaver"||e==="group_screensaver"||e==="batch_screensaver",n=t.state?.config||{},a=o?.initialMode??"photos",l=o?.initialCollectionId??O,c=o?.initialSelectedIds?[...o.initialSelectedIds]:[];if(!i&&!s){let m=String(r?n.screensaver_photo_mode||"off":n.wallpaper_mode||"off");a=m==="collection"?"collection":"photos";let p=String(r?n.screensaver_photo_source||"":n.wallpaper_source||"");l=String(r?n.screensaver_photo_collection||O:n.wallpaper_collection||O);let h=Array.isArray(r?n.screensaver_photo_ids:n.wallpaper_favorites)?r?n.screensaver_photo_ids:n.wallpaper_favorites:[];c=m==="single"?p?[p]:[]:m==="custom"||h.length>0?h:p?[p]:[]}let u=!!(o?.singleOnly||s),d=Array.from(new Set(c.map(m=>String(m||"").trim()).filter(Boolean))).slice(0,u?1:void 0);t.photoPickerModal={...G(),open:!0,target:e,mode:u?"photos":a,collectionId:l||O,selectedIds:d,search:"",filterCollection:O,busy:!1,page:1,groupId:String(o?.groupId||""),singleOnly:u,batchKey:String(o?.batchKey||"")},t.host.requestUpdate(),ki(t,!0)}function Sn(t){t.photoPickerModal.busy||(t.modalError="",Tt+=1,t.photoPickerModal=G(),t.host.requestUpdate())}async function kn(t){let e=t.photoPickerModal;if(!e.open||e.busy)return;let o=Array.from(new Set(e.selectedIds.map(c=>String(c||"").trim()).filter(Boolean)));if(e.target==="batch_wallpaper"||e.target==="batch_screensaver"){let c=e.batchKey||(e.target==="batch_screensaver"?"screensaver_photo_source":"wallpaper_source"),u=o[0]||"";t.groups.stageBatchSetting(c,u),t.photoPickerModal=G(),t.host.requestUpdate();return}if(e.target==="group_wallpaper"||e.target==="group_screensaver"){let c=e.groupId;if(!c){t.photoPickerModal=G(),t.host.requestUpdate();return}let u=e.target==="group_screensaver";t.photoPickerModal={...e,selectedIds:o,busy:!0},t.host.requestUpdate();let d=e.mode==="collection"?"collection":o.length===1?"single":"custom",m=u?d==="collection"?{screensaver_photo_mode:"collection",screensaver_photo_collection:e.collectionId,screensaver_photo_source:"",screensaver_photo_ids:[]}:d==="single"?{screensaver_photo_mode:"single",screensaver_photo_source:o[0]||"",screensaver_photo_collection:"",screensaver_photo_ids:[]}:{screensaver_photo_mode:"custom",screensaver_photo_source:"",screensaver_photo_collection:"",screensaver_photo_ids:o}:d==="collection"?{wallpaper_mode:"collection",wallpaper_collection:e.collectionId,wallpaper_source:"",wallpaper_favorites:[]}:d==="single"?{wallpaper_mode:"single",wallpaper_source:o[0]||"",wallpaper_collection:"",wallpaper_favorites:[]}:{wallpaper_mode:"custom",wallpaper_source:"",wallpaper_collection:"",wallpaper_favorites:o};await t.groups.updateGroupBaseline(c,m),t.photoPickerModal=G(),t.host.requestUpdate();return}let i=e.target==="screensaver";t.photoPickerModal={...e,selectedIds:o,busy:!0},t.host.requestUpdate();let s=t.state?.config||{},r=Number(i?s.screensaver_cycle_minutes??5:s.wallpaper_cycle_minutes??0),n=e.mode==="collection"?"collection":o.length===1?"single":"custom",a=n==="single"?0:r>0?r:i?5:15;await Dt(t,{target:e.target,mode:n,...n==="single"&&o[0]!==void 0?{sourceId:o[0]}:{},...n==="collection"?{collectionId:e.collectionId}:{},...n==="custom"?{photoIds:o}:{},cycleMinutes:a,...i?{shuffle:!!s.screensaver_shuffle}:{}})?t.photoPickerModal=G():t.photoPickerModal={...t.photoPickerModal,busy:!1},t.host.requestUpdate()}var xn=220;function Mi(t){return typeof t=="boolean"?t:t!=null?String(t):""}var go=class{store;editSeqCounter=0;systemSaveGen=0;systemSaveChain=Promise.resolve();inFlightSystemPatch={};inFlightSystemBatches=[];systemBatchCounter=0;systemKeySeqs=new Map;pendingSystemKeySeqs={};pendingSystemDomMap={};pendingSystemExpectedRev=0;systemOwnRevRange=null;deviceSaveGen=new Map;deviceSaveChains=new Map;inFlightDeviceBatches=new Map;deviceBatchCounter=0;deviceKeySeqs=new Map;deviceOwnRevRanges=new Map;constructor(e){this.store=e}isHostDisconnected(){return this.store.host.isConnected===!1}getEffectiveSystemPatch(){return{...this.inFlightSystemPatch,...this.store.pendingSystemPatch}}getEffectiveDevicePatch(e){let o={};for(let s of this.inFlightDeviceBatches.get(e)||[])Object.assign(o,s.patch);let i=this.store.pendingDeviceBuckets.get(e)?.patch;return i&&Object.assign(o,i),o}getAllEffectiveDevicePatches(){let e=new Map,o=new Set([...this.inFlightDeviceBatches.keys(),...this.store.pendingDeviceBuckets.keys()]);for(let i of o){let s=this.getEffectiveDevicePatch(i);Object.keys(s).length>0&&e.set(i,s)}return e}discardDeviceBucket(e){this.deviceSaveGen.set(e,(this.deviceSaveGen.get(e)??0)+1);let o=this.store.pendingDeviceBuckets.get(e);o?.timer&&(clearTimeout(o.timer),o.timer=null),this.store.pendingDeviceBuckets.delete(e),this.inFlightDeviceBatches.delete(e),this.deviceKeySeqs.delete(e),this.deviceSaveChains.delete(e),this.deviceOwnRevRanges.delete(e)}enqueueDeviceTask(e,o){let s=(this.deviceSaveChains.get(e)??Promise.resolve()).then(()=>o());return this.deviceSaveChains.set(e,s.then(()=>{},()=>{})),s}abortDevicePendingOnConflict(e){this.deviceSaveGen.set(e,(this.deviceSaveGen.get(e)??0)+1);let o={};for(let s of this.inFlightDeviceBatches.get(e)||[])Object.assign(o,s.domKeyMap);let i=this.store.pendingDeviceBuckets.get(e);return i&&(Object.assign(o,i.domKeyMap),i.timer&&(clearTimeout(i.timer),i.timer=null)),this.store.pendingDeviceBuckets.delete(e),this.inFlightDeviceBatches.delete(e),this.deviceOwnRevRanges.delete(e),o}abortSystemPendingOnConflict(){this.systemSaveGen+=1;let e={};for(let o of this.inFlightSystemBatches)Object.assign(e,o.domKeyMap);Object.assign(e,this.pendingSystemDomMap),this.inFlightSystemBatches.length=0,this.store.systemSaveTimer&&(clearTimeout(this.store.systemSaveTimer),this.store.systemSaveTimer=null),this.store.pendingSystemPatch={},this.store.pendingSystemPrevious={},this.pendingSystemKeySeqs={},this.pendingSystemDomMap={},this.pendingSystemExpectedRev=0,this.systemOwnRevRange=null;for(let o of Object.keys(this.inFlightSystemPatch))delete this.inFlightSystemPatch[o];return e}getDeviceKeySeqMap(e){let o=this.deviceKeySeqs.get(e);return o||(o=new Map,this.deviceKeySeqs.set(e,o)),o}stageDeviceSetting(e,o,i,s=xn){let r=this.store.activeSubentryId;if(!r||this.store.deviceLoading)return;let n=this.store.pendingDeviceBuckets.get(r),a=this.store.state?.system_devices?.find(_=>_.subentry_id===r),l=(this.store.state?.subentry_id===r?this.store.state.title:"")||a?.title||r;n||(n={targetSubentryId:r,targetTitle:l,patch:{},previousValues:{},keySeqs:{},domKeyMap:{},expectedRev:this.store.getKnownDeviceConfigRev(r),timer:null},this.store.pendingDeviceBuckets.set(r,n));let c=!!(this.store.state&&this.store.state.subentry_id===r),u=c?this.store.state?.config||{}:{},d=c&&this.store.state?kt(this.store.state,{[e]:o}):{[e]:o},m=n,p=_=>{_ in m.previousValues||(m.previousValues[_]=u[_]!==void 0?structuredClone(u[_]):void 0)};p(e),p("device_group");for(let _ of Object.keys(d))p(_);i&&!(`__dom:${i}`in m.previousValues)&&(m.previousValues[`__dom:${i}`]=m.previousValues[e]);let h=++this.editSeqCounter,g=this.getDeviceKeySeqMap(r);g.set(e,h),m.keySeqs[e]=h;for(let _ of Object.keys(d))g.set(_,h),m.keySeqs[_]=h;if(i&&(g.set(`__dom:${i}`,h),m.keySeqs[`__dom:${i}`]=h,m.domKeyMap[i]=e),m.patch[e]=o,this.store.state)if(c){let _={...this.store.state,config:{...this.store.state.config}};Ne(_,{[e]:o}),this.store.state=_}else e==="device_remote_group"&&Array.isArray(this.store.state.system_devices)&&(this.store.state={...this.store.state,system_devices:this.store.state.system_devices.map(_=>_.subentry_id===r?{..._,device_remote_group:String(o||"area_auto")}:_)});m.timer&&clearTimeout(m.timer),m.timer=setTimeout(()=>{this.flushDeviceBucket(r)},Math.max(0,s)),this.store.host.requestUpdate()}flushDeviceBucket(e,o){let i=this.store.pendingDeviceBuckets.get(e),s=this.deviceSaveChains.get(e)??Promise.resolve();if(!i)return s;i.timer&&(clearTimeout(i.timer),i.timer=null);let r={...i.patch},n={...i.previousValues},a={...i.keySeqs},l={...i.domKeyMap},c=i.targetTitle,u=i.expectedRev??0,d=!!o?.fromModal;if(this.store.pendingDeviceBuckets.delete(e),Object.keys(r).length===0)return s;let m=++this.deviceBatchCounter,p=this.inFlightDeviceBatches.get(e)||[];p.push({id:m,patch:r,domKeyMap:l}),this.inFlightDeviceBatches.set(e,p);let h=this.deviceSaveGen.get(e)??0,g=s.then(async()=>{let _=()=>{let S=this.inFlightDeviceBatches.get(e);if(!S)return;let k=S.filter(A=>A.id!==m);k.length===0?this.inFlightDeviceBatches.delete(e):this.inFlightDeviceBatches.set(e,k)};if(h!==(this.deviceSaveGen.get(e)??0)){_();return}let f=this.getDeviceKeySeqMap(e),w=this.deviceOwnRevRanges.get(e),v=u;w&&v>=w.baseRev&&v<w.latestRev?v=w.latestRev:v<=0&&(v=this.store.getKnownDeviceConfigRev(e));let x={config:r};v>0&&(x.expected_config_rev=v);try{let S=await this.store.ws.runDeviceCommand(e,"save_device_config",x);if(_(),h!==(this.deviceSaveGen.get(e)??0))return;if(S&&S.subentry_id===e&&S.device_config_rev>0){this.store.recordKnownDeviceConfigRev(e,S.device_config_rev);let k=this.deviceOwnRevRanges.get(e);k&&v===k.latestRev?this.deviceOwnRevRanges.set(e,{baseRev:k.baseRev,latestRev:S.device_config_rev}):v>0&&this.deviceOwnRevRanges.set(e,{baseRev:v,latestRev:S.device_config_rev})}if(!this.inFlightDeviceBatches.has(e)&&!this.store.pendingDeviceBuckets.has(e)&&this.deviceOwnRevRanges.delete(e),this.isHostDisconnected())return;S&&this.store.ingestPayload(S,!1),this.store.showSavedToast()}catch(S){if(_(),b(S)||this.store.studioRevMismatch||h!==(this.deviceSaveGen.get(e)??0))return;if(P(S)){let L=this.abortDevicePendingOnConflict(e),z={...l,...L};if(this.isHostDisconnected()||(await this.store.refreshState(),this.isHostDisconnected()))return;if(this.store.activeSubentryId===e&&this.store.state?.subentry_id===e){let ke=this.store.state.config||{},xe={};for(let[X,st]of Object.entries(z))xe[X]=Mi(ke[st]);Object.keys(xe).length>0&&(this.store.mergeDomRevert(xe),this.store.host.requestUpdate())}this.store.showToast(this.store.t("sync.conflict_reloaded"),!0,void 0,{targetModal:d});return}!this.inFlightDeviceBatches.has(e)&&!this.store.pendingDeviceBuckets.has(e)&&this.deviceOwnRevRanges.delete(e);let k={};for(let[L,z]of Object.entries(n))if(L.startsWith("__dom:")){if(f.get(L)!==a[L])continue;k[L.slice(6)]=Mi(z)}let A="device_remote_group"in n&&f.get("device_remote_group")===a.device_remote_group,E="device_group"in n&&f.get("device_group")===a.device_group;if(this.store.state){let L=this.store.state.device_groups||[],z=String(n.device_group||"custom").trim()||"custom",ke=z==="custom"?this.store.t("common.custom"):L.find(X=>X.id===z)?.name||z,xe=(A||E)&&Array.isArray(this.store.state.system_devices)?this.store.state.system_devices.map(X=>X.subentry_id===e?{...X,...A?{device_remote_group:String(n.device_remote_group||"area_auto")}:{},...E?{device_group:z,device_group_name:ke}:{}}:X):this.store.state.system_devices;if(this.store.state.subentry_id===e){let X={...this.store.state.config},st={};for(let[Ce,Do]of Object.entries(n))Ce.startsWith("__dom:")||Ce in a&&f.get(Ce)!==a[Ce]||(Do===void 0?delete X[Ce]:(X[Ce]=Do,st[Ce]=Do));let Mo={...this.store.state,system_devices:xe,config:X};Object.keys(st).length>0&&Ne(Mo,st,!0);let Ui=this.getEffectiveDevicePatch(e);Object.keys(Ui).length>0&&Ne(Mo,Ui),this.store.state=Mo}else xe!==this.store.state.system_devices&&(this.store.state={...this.store.state,system_devices:xe})}if(this.isHostDisconnected())return;this.store.activeSubentryId===e&&Object.keys(k).length>0&&this.store.mergeDomRevert(k);let V=y(S,this.store.t("sync.save_device_failed")),K=this.store.activeSubentryId!==e&&c?this.store.t("sync.save_device_named_failed",{title:c,error:V}):V;this.store.showToast(K,!0,void 0,{targetModal:d}),this.store.host.requestUpdate()}});return this.deviceSaveChains.set(e,g),g}stageSystemSetting(e,o,i,s=xn){let r=String(e);if(Object.keys(this.store.pendingSystemPatch).length===0&&(this.pendingSystemExpectedRev=this.store.state?.system_config_rev??0),!(r in this.store.pendingSystemPrevious)){let a=this.store.state?.system_config?.[r];pi(r)&&Array.isArray(a)?this.store.pendingSystemPrevious[r]=ee(a,J[r]):this.store.pendingSystemPrevious[r]=a!==void 0?structuredClone(a):void 0}if(i&&!(`__dom:${i}`in this.store.pendingSystemPrevious)){let a=this.store.pendingSystemPrevious[r];(typeof a=="string"||typeof a=="number"||typeof a=="boolean")&&(this.store.pendingSystemPrevious[`__dom:${i}`]=a)}let n=++this.editSeqCounter;this.systemKeySeqs.set(r,n),this.pendingSystemKeySeqs[r]=n,i&&(this.systemKeySeqs.set(`__dom:${i}`,n),this.pendingSystemKeySeqs[`__dom:${i}`]=n,this.pendingSystemDomMap[i]=r),this.store.pendingSystemPatch[r]=o,this.store.state?.system_config&&(this.store.state={...this.store.state,system_config:{...this.store.state.system_config,[r]:o}}),this.store.systemSaveTimer&&clearTimeout(this.store.systemSaveTimer),this.store.systemSaveTimer=setTimeout(()=>{this.flushSystemSettings()},Math.max(0,s)),this.store.host.requestUpdate()}flushSystemSettings(e){this.store.systemSaveTimer&&(clearTimeout(this.store.systemSaveTimer),this.store.systemSaveTimer=null);let o={...this.store.pendingSystemPatch},i={...this.store.pendingSystemPrevious},s={...this.pendingSystemKeySeqs},r={...this.pendingSystemDomMap},n=this.pendingSystemExpectedRev,a=!!e?.fromModal;if(this.store.pendingSystemPatch={},this.store.pendingSystemPrevious={},this.pendingSystemKeySeqs={},this.pendingSystemDomMap={},this.pendingSystemExpectedRev=0,Object.keys(o).length===0)return this.systemSaveChain;let l=++this.systemBatchCounter;this.inFlightSystemBatches.push({id:l,domKeyMap:r}),Object.assign(this.inFlightSystemPatch,o);let c=this.systemSaveGen;return this.systemSaveChain=this.systemSaveChain.then(async()=>{let u=()=>{let p=this.inFlightSystemBatches.findIndex(h=>h.id===l);p>=0&&this.inFlightSystemBatches.splice(p,1);for(let h of Object.keys(o))this.systemKeySeqs.get(h)===s[h]&&delete this.inFlightSystemPatch[h]};if(c!==this.systemSaveGen){u();return}let d=n;this.systemOwnRevRange&&d>=this.systemOwnRevRange.baseRev&&d<this.systemOwnRevRange.latestRev?d=this.systemOwnRevRange.latestRev:d<=0&&(d=this.store.state?.system_config_rev??0);let m={config:o};d>0&&(m.expected_config_rev=d);try{let p=await this.store.ws.runSystemCommand("save_system_config",m,this.store.activeSubentryId||null);if(u(),c!==this.systemSaveGen||(p&&p.system_config_rev>0&&(this.systemOwnRevRange&&d===this.systemOwnRevRange.latestRev?this.systemOwnRevRange={baseRev:this.systemOwnRevRange.baseRev,latestRev:p.system_config_rev}:d>0&&(this.systemOwnRevRange={baseRev:d,latestRev:p.system_config_rev})),Object.keys(this.inFlightSystemPatch).length===0&&Object.keys(this.store.pendingSystemPatch).length===0&&(this.systemOwnRevRange=null),this.isHostDisconnected()))return;p&&this.store.ingestPayload(p,!1),this.store.showSavedToast()}catch(p){if(u(),b(p)||this.store.studioRevMismatch||c!==this.systemSaveGen)return;if(P(p)){let g=this.abortSystemPendingOnConflict(),_={...r,...g};if(this.isHostDisconnected()||(await this.store.refreshState(),this.isHostDisconnected()))return;if(this.store.state?.system_config){let f=this.store.state.system_config,w={};for(let[v,x]of Object.entries(_))w[v]=Mi(f[x]);Object.keys(w).length>0&&(this.store.mergeDomRevert(w),this.store.host.requestUpdate())}this.store.showToast(this.store.t("sync.conflict_reloaded"),!0,void 0,{targetModal:a});return}Object.keys(this.inFlightSystemPatch).length===0&&Object.keys(this.store.pendingSystemPatch).length===0&&(this.systemOwnRevRange=null);let h={};if(this.store.state?.system_config){let g=this.store.state.system_config,_={...g};for(let[v,x]of Object.entries(i))if(!(v in s&&this.systemKeySeqs.get(v)!==s[v]))if(v.startsWith("__dom:")){let S=v.slice(6);h[S]=typeof x=="boolean"?x:String(x??"")}else x===void 0?delete _[v]:_[v]=x;let f=this.getEffectiveSystemPatch();Object.assign(_,f);let w={...this.store.state,system_config:_};po(this.store,w,g),this.store.state=w}if(this.isHostDisconnected())return;Object.keys(h).length>0&&this.store.mergeDomRevert(h),this.store.showToast(y(p,this.store.t("sync.save_system_failed")),!0,void 0,{targetModal:a}),this.store.host.requestUpdate()}}),this.systemSaveChain}async flushAllPendingSettings(){let e=[];Object.keys(this.store.pendingSystemPatch).length>0&&e.push(this.flushSystemSettings());for(let o of Array.from(this.store.pendingDeviceBuckets.keys()))e.push(this.flushDeviceBucket(o));await Promise.allSettled(e)}};var Cn=[],An={};var Ya={none:"sc_action.none",inspect:"sc_action.inspect",toggle:"sc_action.toggle",turn_on:"sc_action.turn_on",turn_off:"sc_action.turn_off",open_cover:"sc_action.open",close_cover:"sc_action.close",stop_cover:"sc_action.stop",open_valve:"sc_action.open",close_valve:"sc_action.close",stop_valve:"sc_action.stop",trigger:"sc_action.trigger",press:"sc_action.press",lock:"sc_action.lock",unlock:"sc_action.unlock",disarm:"sc_action.disarm",arm_home:"sc_action.arm_home",arm_away:"sc_action.arm_away",arm_night:"sc_action.arm_night",arm_vacation:"sc_action.arm_vacation",start:"sc_action.start",pause:"sc_action.pause",return_to_base:"sc_action.return_to_base",stop:"sc_action.stop",clean_spot:"sc_action.spot_clean",locate:"sc_action.locate",start_mowing:"sc_action.start_mowing",dock:"sc_action.dock",media_play_pause:"sc_action.play_pause",media_next_track:"sc_action.next_track",select_next:"sc_action.next_option",select_previous:"sc_action.previous_option"},Xa={scene:{turn_on:"sc_action.activate"},script:{turn_on:"sc_action.run",turn_off:"sc_action.stop"},automation:{toggle:"sc_action.toggle_enable",turn_on:"sc_action.enable",turn_off:"sc_action.disable"},lock:{open:"sc_action.unlatch"}},Je=Object.fromEntries(Object.entries(Fi).map(([t,e])=>[t,e.map(o=>({action:o,labelKey:Xa[t]?.[o]??Ya[o]??"sc_action.none"}))])),Za={alarm_control_panel:"sc_domain.alarm_control_panel",automation:"sc_domain.automation",binary_sensor:"sc_domain.binary_sensor",button:"sc_domain.button",climate:"sc_domain.climate",counter:"sc_domain.counter",cover:"sc_domain.cover",device_tracker:"sc_domain.device_tracker",fan:"sc_domain.fan",humidifier:"sc_domain.humidifier",input_boolean:"sc_domain.input_boolean",input_button:"sc_domain.input_button",input_number:"sc_domain.input_number",input_select:"sc_domain.input_select",lawn_mower:"sc_domain.lawn_mower",light:"sc_domain.light",lock:"sc_domain.lock",media_player:"sc_domain.media_player",number:"sc_domain.number",person:"sc_domain.person",scene:"sc_domain.scene",script:"sc_domain.script",select:"sc_domain.select",sensor:"sc_domain.sensor",siren:"sc_domain.siren",switch:"sc_domain.switch",vacuum:"sc_domain.vacuum",valve:"sc_domain.valve",water_heater:"sc_domain.water_heater",weather:"sc_domain.weather"};function Ru(t,e=o=>Ee[o]){let o=Za[t];return o?e(o):t}function Iu(t,e,o=i=>Ee[i]){let s=(Je[t]||[]).find(r=>r.action===e);return s?o(s.labelKey):e}var Qa={"app:pinned":"mdi:pin","app:music":"mdi:music","music:speakers":"mdi:speaker-multiple","music:library":"mdi:music-box","music:favorites":"mdi:heart","music:playlists":"mdi:playlist-music","music:queue":"mdi:playlist-play","music:album_tracks":"mdi:album","music:lyrics":"mdi:script-text","music:info":"mdi:information","app:home_hub":"mdi:home","home_hub:alarm":"mdi:shield-home","home_hub:intercom":"mdi:bullhorn","home_hub:thermostat":"mdi:thermostat","home_hub:entry":"mdi:lock","home_hub:vacuum":"mdi:robot-vacuum","app:cameras":"mdi:cctv","cameras:grid":"mdi:view-grid","cameras:single":"mdi:video","cameras:carousel":"mdi:view-carousel","cameras:pinned":"mdi:pin","app:area":"mdi:sofa","area:picker":"mdi:floor-plan","area:pinned":"mdi:pin","area:scene":"mdi:shimmer","area:light":"mdi:lightbulb","area:cover":"mdi:blinds-horizontal","area:climate":"mdi:thermometer","area:fan":"mdi:fan","area:switch":"mdi:toggle-switch","area:media":"mdi:television-speaker","app:remote":"mdi:remote-tv","remote:devices":"mdi:remote","app:weather":"mdi:weather-partly-cloudy","weather:current":"mdi:weather-partly-cloudy","weather:forecast":"mdi:calendar-week","weather:sun":"mdi:white-balance-sunny","weather:moon":"mdi:moon-waning-crescent","app:time":"mdi:clock","time:clock":"mdi:clock","time:timers":"mdi:timer-sand","time:alarms":"mdi:alarm","time:stopwatch":"mdi:timer","app:clock":"mdi:clock","app:calendar":"mdi:calendar","calendar:overview":"mdi:calendar-text","calendar:day":"mdi:calendar-today","calendar:week":"mdi:calendar-week","calendar:month":"mdi:calendar-month","app:tools":"mdi:view-grid","tools:stopwatch":"mdi:timer","tools:level":"mdi:spirit-level","tools:flashlight":"mdi:flashlight","tools:calculator":"mdi:calculator-variant","tools:dice":"mdi:dice-5","tools:coin_flip":"mdi:alpha-c-circle","app:games":"mdi:controller","games:marbles":"mdi:billiards","games:archery":"mdi:bullseye-arrow","games:bricks":"mdi:wall","games:blocks":"mdi:toy-brick","games:drop_four":"mdi:dots-grid","settings:display":"mdi:brightness-6","settings:interface":"mdi:apps","settings:audio":"mdi:volume-high","settings:power":"mdi:power-sleep","settings:presence":"mdi:bluetooth-connect","settings:system":"mdi:cog","settings:update":"mdi:cellphone-arrow-down","settings:info":"mdi:information"},Ja=/^mdi:[a-z0-9]+(?:-[a-z0-9]+)*$/,el=/^[a-z0-9]+(?:-[a-z0-9]+)*$/;function Fe(t){let e=String(t??"").trim().toLowerCase().replace(/_/g,"-");return e?(e.startsWith("mdi-")?e=`mdi:${e.slice(4)}`:!e.startsWith("mdi:")&&el.test(e)&&(e=`mdi:${e}`),Ja.test(e)?e:""):""}var ze=["mdi:pin","mdi:pin-outline","mdi:bell-ring","mdi:bell","mdi:bell-alert","mdi:bullhorn","mdi:lifebuoy","mdi:alert-circle","mdi:hand-wave","mdi:baby-carriage","mdi:baby-bottle-outline","mdi:baby-face-outline","mdi:cradle-outline","mdi:human-male-female-child","mdi:account-heart","mdi:heart","mdi:medical-bag","mdi:phone-in-talk","mdi:message-alert","mdi:flash","mdi:lightning-bolt","mdi:star","mdi:shimmer","mdi:magic-staff","mdi:check-circle","mdi:lightbulb","mdi:lightbulb-on","mdi:lightbulb-outline","mdi:lightbulb-group","mdi:lamp","mdi:desk-lamp","mdi:floor-lamp","mdi:ceiling-light","mdi:chandelier","mdi:coach-lamp","mdi:outdoor-lamp","mdi:wall-sconce","mdi:led-strip-variant","mdi:string-lights","mdi:track-light","mdi:lava-lamp","mdi:candle","mdi:fireplace","mdi:brightness-6","mdi:creation","mdi:palette","mdi:toggle-switch","mdi:toggle-switch-off-outline","mdi:power","mdi:power-plug","mdi:power-socket-us","mdi:power-socket-eu","mdi:light-switch","mdi:battery-charging","mdi:solar-power","mdi:ev-station","mdi:car-electric","mdi:blinds-horizontal","mdi:blinds-horizontal-closed","mdi:blinds-open","mdi:blinds-vertical","mdi:curtains","mdi:curtains-closed","mdi:roller-shade","mdi:roller-shade-closed","mdi:window-shutter","mdi:window-shutter-open","mdi:window-open-variant","mdi:window-closed-variant","mdi:garage","mdi:garage-open","mdi:garage-variant","mdi:garage-open-variant","mdi:gate","mdi:gate-open","mdi:door","mdi:door-open","mdi:door-closed","mdi:door-sliding","mdi:awning-outline","mdi:lock","mdi:lock-open","mdi:lock-smart","mdi:key-variant","mdi:shield-home","mdi:shield-lock","mdi:shield-check","mdi:shield-moon","mdi:shield-airplane","mdi:security","mdi:alarm-light","mdi:cctv","mdi:video","mdi:webcam","mdi:doorbell-video","mdi:motion-sensor","mdi:smoke-detector-variant","mdi:thermostat","mdi:thermometer","mdi:fire","mdi:snowflake","mdi:sun-snowflake-variant","mdi:fan","mdi:ceiling-fan","mdi:air-purifier","mdi:air-humidifier","mdi:water-percent","mdi:water-boiler","mdi:water","mdi:water-pump","mdi:pipe-valve","mdi:sprinkler-variant","mdi:faucet","mdi:radiator","mdi:hvac","mdi:robot-vacuum","mdi:robot-mower","mdi:washing-machine","mdi:tumble-dryer","mdi:dishwasher","mdi:fridge-outline","mdi:stove","mdi:coffee-maker","mdi:kettle-steam","mdi:music","mdi:music-note","mdi:playlist-music","mdi:playlist-play","mdi:radio","mdi:podcast","mdi:speaker","mdi:speaker-multiple","mdi:cast-audio","mdi:television","mdi:television-speaker","mdi:remote","mdi:remote-tv","mdi:play-pause","mdi:play","mdi:pause","mdi:skip-next","mdi:volume-high","mdi:volume-mute","mdi:movie-open","mdi:controller","mdi:gamepad-variant","mdi:headphones","mdi:script-text-play","mdi:script-text","mdi:robot","mdi:gesture-tap-button","mdi:cog","mdi:cog-play","mdi:autorenew","mdi:timer-play","mdi:weather-night","mdi:sleep","mdi:bed","mdi:coffee","mdi:silverware-fork-knife","mdi:party-popper","mdi:airplane","mdi:home-export-outline","mdi:home-import-outline","mdi:briefcase","mdi:laptop","mdi:book-open-variant","mdi:meditation","mdi:dumbbell","mdi:home","mdi:home-outline","mdi:sofa","mdi:bed-king-outline","mdi:desk","mdi:countertop-outline","mdi:shower-head","mdi:bathtub-outline","mdi:stairs","mdi:balcony","mdi:flower","mdi:tree","mdi:pine-tree","mdi:pool","mdi:grill","mdi:car","mdi:bicycle","mdi:dog","mdi:cat","mdi:paw","mdi:weather-sunny","mdi:weather-partly-cloudy","mdi:weather-cloudy","mdi:weather-rainy","mdi:weather-pouring","mdi:weather-snowy","mdi:weather-lightning","mdi:weather-windy","mdi:white-balance-sunny","mdi:moon-waning-crescent","mdi:moon-full","mdi:clock-outline","mdi:alarm","mdi:timer-sand","mdi:timer-outline","mdi:calendar","mdi:calculator-variant","mdi:flashlight","mdi:spirit-level","mdi:dice-5","mdi:compass-outline","mdi:map-marker","mdi:apps","mdi:folder-open","mdi:view-grid","mdi:view-grid-outline","mdi:form-select"],tl="./latter-studio-mdi.js?v=5b5dad0000fc8b54",be=Cn,_o=An,It=null,fo=null,vo=null,Et=null,Di=null,Ri=null,Rt=null;function ol(){return Di===null&&(Di=new Set(ze)),Di}function il(t,e){if(e==="all")return!0;let o=t.endsWith("-outline");return e==="outline"?o:!o}function sl(t){let e=[],o="";for(let i of t)for(let s of i.split("|")){if(!s)continue;let r=s[0];if(!r)continue;let n=parseInt(r,36),a=o.slice(0,n)+s.slice(1);o=a,e.push(`mdi:${a}`)}return e}function Eu(){return be.length>0}function rl(t,e){!Array.isArray(t)||t.length===0||(be=t,e&&typeof e=="object"&&(_o=e),It=null,fo=null,vo=null,Et=null)}function Tn(){return be.length>0?Promise.resolve():Rt||(Rt=import(tl).then(t=>{t&&Array.isArray(t.PACKED_MDI_CHUNKS)&&rl(t.PACKED_MDI_CHUNKS,t.MDI_SEARCH_SYNONYMS)}).catch(t=>{throw Rt=null,t}),Rt)}function yo(){return be.length===0?ze:(It!==null||(It=sl(be)),It)}function Pn(){return fo===null&&(fo=new Set(yo())),fo}function nl(){if(vo!==null)return vo;let t=yo(),e=0;for(let i of t)i.endsWith("-outline")&&(e+=1);let o={solid:t.length-e,outline:e};return be.length>0&&(vo=o),o}function al(t){if(Et!==null&&Et.length>=t)return Et.slice(0,t);let e=new Set,o=[],i=s=>{e.has(s)||(e.add(s),o.push(s))};for(let s of ze)s.endsWith("-outline")&&i(s);if(be.length>0){let s=Pn();for(let r of ze)if(!r.endsWith("-outline")){let n=`${r}-outline`;s.has(n)&&i(n)}if(o.length<t){for(let r of yo())if(r.endsWith("-outline")&&(i(r),o.length>=t))break}Et=o}return o.slice(0,t)}function Oi(t){let e=Fe(t);return e?be.length===0?(Ri===null&&(Ri=new Set([...ze,...Object.values(Qa)])),Ri.has(e)):Pn().has(e):!1}function Ii(t,e){return t===e||t.startsWith(`${e}-`)||t.endsWith(`-${e}`)?!0:t.includes(`-${e}-`)}function Ei(t){let e=_o[t];if(e&&e.length>0)return e;if(t.length>4&&t.endsWith("es")){let o=t.slice(0,-2),i=_o[o];if(i&&i.length>0)return i}if(t.length>3&&t.endsWith("s")){let o=t.slice(0,-1),i=_o[o];if(i&&i.length>0)return i}return[]}function Ou(t,e=120,o="all"){let s=String(t||"").trim().toLowerCase().replace(/^mdi[-:]/,"").replace(/[_\s]+/g,"-").split("-").filter(Boolean);if(s.length===0){if(o==="all")return{items:ze.slice(0,e),totalMatches:7447};let h=nl();return o==="solid"?{items:ze.filter(_=>!_.endsWith("-outline")).slice(0,e),totalMatches:h.solid}:{items:al(e),totalMatches:h.outline}}let r=s[0]??"",n=s.join("-"),a=s.join(""),l=new Set;for(let h of Ei(n))l.add(h);if(a!==n)for(let h of Ei(a))l.add(h);let c=s.map(h=>Ei(h)),u=l.size>0||c.some(h=>h.length>0),d=s.length===1&&n.length<=2&&l.size>0,m=ol(),p=[];for(let h of yo()){if(!il(h,o))continue;let g=h.slice(4),_=!0;for(let v of s)if(!g.includes(v)){_=!1;break}if(_){let v=3;g===n?v=0:d?g.startsWith(`${n}-`)?v=1:Ii(g,n)?v=2:v=5:g.startsWith(n)?v=1:r&&(g.includes(`-${r}`)||g.startsWith(r))&&(v=2),p.push({slug:h,rank:v,subRank:0});continue}if(!u)continue;let f=!1,w=!1;if(l.size>0){for(let v of l)if(Ii(g,v)&&(f=!0,g===v||g===`${v}-outline`)){w=!0;break}}if(!f&&s.length>1){let v=!0,x=!1;for(let S=0;S<s.length;S+=1){let k=s[S]??"";if(g.includes(k))continue;let E=(c[S]??[]).find(V=>Ii(g,V));if(!E){v=!1;break}x=!0,(g===E||g===`${E}-outline`)&&(w=!0)}v&&x&&(f=!0)}if(f){let v=(w?0:2)+(m.has(h)?0:1);p.push({slug:h,rank:4,subRank:v})}}return p.sort((h,g)=>h.rank-g.rank||h.subRank-g.subRank||h.slug.localeCompare(g.slug)),{items:p.slice(0,e).map(h=>h.slug),totalMatches:p.length}}var et={area_categories:{key:"area_categories",catalog:Oo,defaultTokens:zo,minRequired:1,nounKey:"common.noun_area_category",allowEmpty:!1,checkPrefFallback:!1},home_categories:{key:"home_categories",catalog:Lo,defaultTokens:Fo,minRequired:1,nounKey:"common.noun_home_category",allowEmpty:!1,checkPrefFallback:!1},tools_items:{key:"tools_items",catalog:rt,defaultTokens:$o,minRequired:1,nounKey:"common.noun_tool",allowEmpty:!1,checkPrefFallback:!0},games_items:{key:"games_items",catalog:nt,defaultTokens:Ho,minRequired:1,nounKey:"common.noun_game",allowEmpty:!1,checkPrefFallback:!0},activity_sources:{key:"activity_sources",catalog:Eo,defaultTokens:Uo,minRequired:0,nounKey:"common.noun_source",allowEmpty:!0,checkPrefFallback:!1}};function tt(t,e){let o=new Map(e.catalog.map(l=>[l.token,l])),i=l=>{let c=o.get(l);return c?q(c,t.state?.capabilities):!1},s=()=>{let l=t.state?.config?.[e.key],c=e.checkPrefFallback?t.entity.getPref(e.key)?.value:void 0,u=l??c;if(u==null)return[...e.defaultTokens];let d=String(u);if(!d.trim())return e.allowEmpty?[]:[...e.defaultTokens];let m=d.split(",").map(p=>p.trim().toLowerCase()).filter((p,h,g)=>!!p&&o.has(p)&&g.indexOf(p)===h);return m.length===0&&!e.allowEmpty?[...e.defaultTokens]:m};return{getEnabled:s,toggle:(l,c)=>{let u=String(l||"").trim().toLowerCase();if(!o.has(u))return;let d=s(),m=d.indexOf(u),p=m>=0,h=c!==void 0?!!c:!p;if(h!==p){if(h)d.push(u);else{if(e.minRequired>0){let g=d.filter(_=>i(_));if(d.length<=e.minRequired||i(u)&&g.length<=e.minRequired){t.showToast(t.t("common.keep_one_enabled",{noun:t.t(e.nounKey)}),!0);return}}d.splice(m,1)}t.entity.stageDeviceSetting(e.key,d.join(","))}},move:(l,c)=>{let u=String(l||"").trim().toLowerCase(),d=s(),m=d.indexOf(u);if(m<0)return;let p=m+c;for(;p>=0&&p<d.length;){let _=d[p];if(_!==void 0&&i(_))break;p+=c}if(p<0||p>=d.length)return;let h=d[m],g=d[p];h===void 0||g===void 0||(d[m]=g,d[p]=h,t.entity.stageDeviceSetting(e.key,d.join(",")))},reorder:(l,c)=>{let u=s(),d=[];for(let h=0;h<u.length;h+=1){let g=u[h];g!==void 0&&i(g)&&d.push(h)}if(l<0||c<0||l>=d.length||c>=d.length||l===c)return;let m=d.map(h=>u[h]).filter(h=>h!==void 0),[p]=m.splice(l,1);if(p!==void 0){m.splice(c,0,p);for(let h=0;h<d.length;h+=1){let g=d[h],_=m[h];g!==void 0&&_!==void 0&&(u[g]=_)}t.entity.stageDeviceSetting(e.key,u.join(","))}}}}function bo(t){return to(t,{maxLength:ds,trimEdges:!0})}var ll=new Set(Bo.map(t=>t.token));function we(t){return String(t??"").trim().toLowerCase()==="inverted"?"inverted":""}function Se(t){let e=String(t??"").trim();if(!e)return"";let o=e.toLowerCase();if(o==="default")return"";if(ll.has(o))return o;let i=St(e);return i||""}function dl(t,e){let o=["shortcut-icon-badge"];we(t)==="inverted"&&o.push("badge-inverted");let i=Se(e);return i&&o.push(Sr(i)?"accent-custom":`accent-${i}`),o.join(" ")}function cl(t){return t.kind==="route"&&Ie.includes(t.target)&&!t.label&&!t.icon&&!we(t.badge_style)&&!Se(t.accent)}function wo(){return No.map(t=>({kind:"route",target:t,action:"",label:"",icon:"",confirm:!1,badge_style:"",accent:""}))}function Li(t,e){let o=t.page,i=t.col,s=t.row;typeof o=="number"&&Number.isInteger(o)&&o>=0&&o<D&&typeof i=="number"&&Number.isInteger(i)&&i>=0&&i<W&&typeof s=="number"&&Number.isInteger(s)&&s>=0&&s<j&&(e.page=o,e.col=i,e.row=s);let r=t.col_span;typeof r=="number"&&Number.isInteger(r)&&r>=2&&r<=W&&(e.col_span=r);let n=t.row_span;typeof n=="number"&&Number.isInteger(n)&&n>=2&&n<=j&&(e.row_span=n)}var Mn=new Map(Lt.map(t=>[t.token,t]));function H(t,e,o,i,s){let r=pe(t,e,o),n=s?Object.keys(s):[],a=n.reduce((c,u)=>Math.max(c,Number(u)||0),0),l=Math.max(1,r.pageCount,n.length>0?a+1:1);return Math.min(D,l+Math.max(0,i))}function So(t,e){if(!Array.isArray(t))return e?wo():[];let o=e?Ge:ht,i=[],s=new Set;for(let r of t){if(!r||typeof r!="object")continue;let n=r,a=String(n.kind||"").trim().toLowerCase();if(a==="route"){let l=String(n.target||"").trim().toLowerCase(),c=Mn.get(l);if(!c||!e&&c.dockOnly)continue;let u=e&&Ie.includes(l),d={kind:"route",target:l,action:"",label:u?"":bo(n.label),icon:u?"":Fe(n.icon),confirm:!1,badge_style:u?"":we(n.badge_style),accent:u?"":Se(n.accent)};e||Li(n,d);let m=!e&&d.page!==void 0?`|${d.page},${d.col},${d.row}`:"",p=`route|${l}|${m}`;if(s.has(p))continue;s.add(p),i.push(d)}else if(a==="entity"){let l=String(n.target||"").trim().toLowerCase(),c=l.indexOf(".");if(c<=0)continue;let u=l.slice(0,c),d=Je[u],m=d?.[0];if(!d||!m)continue;let p=String(n.action||"").trim().toLowerCase(),h=d.some(w=>w.action===p)?p:m.action,g={kind:"entity",target:l,action:h,label:bo(n.label),icon:Fe(n.icon),confirm:h==="none"||h==="inspect"?!1:n.confirm===void 0?e:!!n.confirm,badge_style:we(n.badge_style),accent:Se(n.accent)};e||Li(n,g);let _=!e&&g.page!==void 0?`|${g.page},${g.col},${g.row}`:"",f=`entity|${l}|${h}${_}`;if(s.has(f))continue;s.add(f),i.push(g)}else if(a==="page"&&!e){let l=String(n.target??"").trim();if(!/^(?:0|[1-9]\d?)$/.test(l))continue;let c=Number(l);if(!Number.isInteger(c)||c<0||c>=D)continue;let u=String(c),d={kind:"page",target:u,action:"",label:bo(n.label),icon:Fe(n.icon),confirm:!1,badge_style:we(n.badge_style),accent:Se(n.accent)};Li(n,d);let m=d.page!==void 0?`|${d.page},${d.col},${d.row}`:"",p=`page|${u}|${m}`;if(s.has(p))continue;s.add(p),i.push(d)}if(i.length>=o)break}return i}function Dn(t,e){let o=ue(t.state?.capabilities),i=t.entity.getPinnedItems(),s=t.entity.getPinnedPageTitles(),r=Be(e),n=H(i,o.cols,o.rows,0,s),a=H(i,o.cols,o.rows,0,r);a>n&&(t.pinnedExtraPages=Math.max(0,t.pinnedExtraPages-(a-n))),t.entity.stageDeviceSetting("pinned_page_titles",r)}function ot(t,e,o){let i=So(e,!1);t.entity.stageDeviceSetting("pinned_items",i),o!==void 0&&t.entity.stageDeviceSetting("pinned_page_titles",Be(o))}function Rn(t,e){let o=ue(t.state?.capabilities),i=t.entity.getPinnedItems(),s=t.entity.getPinnedPageTitles(),r=H(i,o.cols,o.rows,t.pinnedExtraPages,s);if(r<=1)return;let{items:n,pageTitles:a}=kr(i,s,e,o.cols,o.rows),l=H(n,o.cols,o.rows,0,a),c=Math.max(1,r-1);t.pinnedExtraPages=Math.max(0,c-l),t.pinnedActivePage=Math.max(0,Math.min(t.pinnedActivePage,c-1)),t.pinnedSelectedIndex=null,ot(t,n,a)}function In(t,e){let o=ue(t.state?.capabilities),i=t.entity.getPinnedItems(),s=t.entity.getPinnedPageTitles(),r=H(i,o.cols,o.rows,0,s),n=Cr(i,e,o.cols,o.rows);if(!n)return;let a=H(n.items,o.cols,o.rows,0,s);a>r&&(t.pinnedExtraPages=Math.max(0,t.pinnedExtraPages-(a-r))),t.pinnedActivePage=n.page,ot(t,n.items)}function En(t,e,o){let i=ue(t.state?.capabilities),s=t.entity.getPinnedItems(),r=t.entity.getPinnedPageTitles(),n=H(s,i.cols,i.rows,t.pinnedExtraPages,r);if(e<0||o<0||e>=n||o>=n||e===o)return;let a=xr(s,r,e,o,i.cols,i.rows);if(!a)return;let l=H(a.items,i.cols,i.rows,0,a.pageTitles);t.pinnedExtraPages=Math.max(0,n-l),t.pinnedActivePage=o,t.pinnedSelectedIndex=null,ot(t,a.items,a.pageTitles)}function On(t,e,o){let i=ue(t.state?.capabilities),s=t.entity.getPinnedItems(),r=t.entity.getPinnedPageTitles();if(!Number.isInteger(e)||e<0||e>=s.length||!Number.isInteger(o)||o<0||o>=D)return null;let n=H(s,i.cols,i.rows,0,r),a=pe(s,i.cols,i.rows),l=a.tiles.find(p=>p.index===e);if(!l||l.page===o)return null;let c=lo(a,o,l.colSpan,l.rowSpan,i.cols,i.rows,e),u=Ar(s,i.cols,i.rows),d=u[e];if(!d)return null;u[e]=Y(d,c.page,c.col,c.row,l.colSpan,l.rowSpan);let m=H(u,i.cols,i.rows,0,r);return m>n&&(t.pinnedExtraPages=Math.max(0,t.pinnedExtraPages-(m-n))),t.pinnedActivePage=c.page,ot(t,u),c.page}function Ln(t,e,o=null,i=null){t.modalError="";let s=e==="dock_items";t.pinnedExtraPagesBeforeShortcutModal=s?null:t.pinnedExtraPages,e==="pinned_items"&&t.appConfigModal?.open&&t.appConfigModal.app==="pinned"?(t.returnToPinnedModal=!0,t.appConfigModal={open:!1,app:null}):t.returnToPinnedModal=!1;let r=s?t.entity.getDockItems():t.entity.getPinnedItems(),n=t.state?.capabilities,a=ue(n),l=s?null:pe(r,a.cols,a.rows),u=Lt.filter(w=>!s&&w.dockOnly||s&&Ie.includes(w.token)?!1:q(w,n))[0]?.token||"weather:moon",d=t.state?.catalog?.shortcut_entities||[],m=d[0],p=m?m.domain:"light",h=Je[p]?.[0]?.action||"toggle",g=s?1:H(r,a.cols,a.rows,t.pinnedExtraPages,t.entity.getPinnedPageTitles()),_=w=>g<=1?0:w===0?1:0,f=o!==null&&o>=0&&o<r.length?r[o]:void 0;if(f&&o!==null){let w=we(f.badge_style),v=Se(f.accent),x=l?.tiles.find(K=>K.index===o),S=s?0:x?.page??Math.max(0,t.pinnedActivePage),k=!s&&x?x.col:null,A=!s&&x?x.row:null,E=s?1:x?.colSpan??1,V=s?1:x?.rowSpan??1;if(f.kind==="entity"){let K=f.target.split(".",1)[0]||p,L=f.action||Je[K]?.[0]?.action||"toggle";t.shortcutModal={open:!0,listKey:e,editIndex:o,kind:"entity",routeTarget:u,pageTarget:_(S),entityDomainFilter:"all",entityTarget:f.target,action:L,label:f.label,icon:f.icon,iconSearch:"",iconStyleFilter:"all",badgeStyle:w,accent:v,confirm:L==="none"||L==="inspect"?!1:!!f.confirm,tilePage:S,tileCol:k,tileRow:A,tileColSpan:E,tileRowSpan:V}}else if(f.kind==="page"&&!s){let K=Number(f.target),L=Number.isInteger(K)&&K>=0&&K<D?K:0;t.shortcutModal={open:!0,listKey:e,editIndex:o,kind:"page",routeTarget:u,pageTarget:L,entityDomainFilter:"all",entityTarget:m?.id||"",action:h,label:f.label,icon:f.icon,iconSearch:"",iconStyleFilter:"all",badgeStyle:w,accent:v,confirm:!1,tilePage:S,tileCol:k,tileRow:A,tileColSpan:E,tileRowSpan:V}}else t.shortcutModal={open:!0,listKey:e,editIndex:o,kind:"route",routeTarget:f.target,pageTarget:_(S),entityDomainFilter:"all",entityTarget:m?.id||"",action:h,label:f.label,icon:f.icon,iconSearch:"",iconStyleFilter:"all",badgeStyle:w,accent:v,confirm:s,tilePage:S,tileCol:k,tileRow:A,tileColSpan:E,tileRowSpan:V}}else{let w=s?0:i?Math.max(0,Math.min(D-1,Math.trunc(i.page))):Math.max(0,t.pinnedActivePage),v=!s&&i?Math.max(0,Math.min(a.cols-1,i.col)):null,x=!s&&i?Math.max(0,Math.min(a.rows-1,i.row)):null;t.shortcutModal={open:!0,listKey:e,editIndex:null,kind:s?"route":d.length>0?"entity":"route",routeTarget:u,pageTarget:_(w),entityDomainFilter:"all",entityTarget:m?.id||"",action:h,label:"",icon:"",iconSearch:"",iconStyleFilter:"all",badgeStyle:"",accent:"",confirm:h==="none"||h==="inspect"?!1:s,tilePage:w,tileCol:v,tileRow:x,tileColSpan:1,tileRowSpan:1}}t.host.requestUpdate(),Tn().then(()=>{t.shortcutModal.open&&t.host.requestUpdate()}).catch(()=>{})}function Bn(t){let e=t.shortcutModal,o=e.listKey==="dock_items",i=o?Ge:ht,s=(o?t.entity.getDockItems():t.entity.getPinnedItems()).map(p=>({...p}));if(e.editIndex===null&&s.length>=i){t.showToast(t.t(o?"shortcuts.max_dock_error":"shortcuts.max_pinned_error",{max:i}),!0);return}let r=e.icon.trim(),n=e.iconSearch.trim(),a="";if(r){let p=Fe(r);if(!p||!Oi(p)){t.showToast(t.t("shortcuts.select_supported_icon"),!0);return}a=p}else if(n){let p=Fe(n);if(p&&Oi(p))a=p;else{t.showToast(t.t("shortcuts.pick_matching_icon"),!0);return}}let l=bo(e.label),c=we(e.badgeStyle),u=Se(e.accent),d;if(e.kind==="route"){let p=e.routeTarget.trim().toLowerCase(),h=Mn.get(p);if(!h||!o&&h.dockOnly||o&&Ie.includes(p)||!q(h,t.state?.capabilities)){t.showToast(t.t("shortcuts.select_app_or_page"),!0);return}d={kind:"route",target:p,action:"",label:l,icon:a,confirm:!1,badge_style:c,accent:u}}else if(e.kind==="page"){let p=Math.trunc(e.pageTarget);if(o||!Number.isInteger(p)||p<0||p>=D){t.showToast(t.t("shortcuts.select_target_page"),!0);return}d={kind:"page",target:String(p),action:"",label:l,icon:a,confirm:!1,badge_style:c,accent:u}}else{let p=e.entityTarget.trim().toLowerCase(),h=p.indexOf(".");if(h<=0){t.showToast(t.t("shortcuts.select_ha_entity"),!0);return}let g=p.slice(0,h),_=Je[g]||[],f=_.some(w=>w.action===e.action)?e.action:_[0]?.action||"";if(!f){t.showToast(t.t("shortcuts.unsupported_domain",{domain:g}),!0);return}d={kind:"entity",target:p,action:f,label:l,icon:a,confirm:f==="none"||f==="inspect"?!1:!!e.confirm,badge_style:c,accent:u}}if(o&&s.findIndex((h,g)=>g!==e.editIndex&&h.kind===d.kind&&h.target===d.target&&h.action===d.action)>=0){t.showToast(t.t("shortcuts.duplicate_error"),!0);return}if(o)e.editIndex!==null&&e.editIndex>=0&&e.editIndex<s.length?s[e.editIndex]=d:s.push(d);else{let p=ue(t.state?.capabilities),h=t.entity.getPinnedPageTitles(),g=pe(s,p.cols,p.rows),_=H(s,p.cols,p.rows,0,h),f=Math.max(1,Math.min(p.cols,Math.trunc(e.tileColSpan||1))),w=Math.max(1,Math.min(p.rows,Math.trunc(e.tileRowSpan||1))),v=Math.max(0,Math.min(D-1,Math.trunc(e.tilePage||0))),x=e.editIndex!==null?e.editIndex:-1,S=null;if(e.tileCol!==null&&e.tileRow!==null)if(Xe(g,x,v,e.tileCol,e.tileRow,f,w,p.cols,p.rows))S={page:v,col:e.tileCol,row:e.tileRow};else{let A=Math.min(e.tileCol,p.cols-f),E=Math.min(e.tileRow,p.rows-w);Xe(g,x,v,A,E,f,w,p.cols,p.rows)&&(S={page:v,col:A,row:E})}S||(S=lo(g,v,f,w,p.cols,p.rows,x)),d=Y(d,S.page,S.col,S.row,f,w),e.editIndex!==null&&e.editIndex>=0&&e.editIndex<s.length?s[e.editIndex]=d:s.push(d),t.pinnedActivePage=S.page;let k=H(s,p.cols,p.rows,0,h);k>_&&(t.pinnedExtraPages=Math.max(0,t.pinnedExtraPages-(k-_)))}let m=!!t.returnToPinnedModal;t.modalError="",t.returnToPinnedModal=!1,t.pinnedExtraPagesBeforeShortcutModal=null,t.shortcutModal={...t.shortcutModal,open:!1},m&&(t.appConfigModal={open:!0,app:"pinned"}),t.entity.stageDeviceSetting(e.listKey,s)}var Nn=8e3,ul=new Set(Ro),pl=new Set(Ve),ml=new Set(Ke),ko=class{store;saves;cameraPreviewCache=new Map;pendingDeviceActions=new Set;devicePrefsIndex=new WeakMap;entityActionSeq=0;entityLatestSeq=new Map;activeEntityKeys=new Map;queuedEntityActions=new Map;tokenLists;constructor(e){this.store=e,this.saves=new go(e),this.tokenLists={area_categories:tt(e,et.area_categories),home_categories:tt(e,et.home_categories),tools_items:tt(e,et.tools_items),games_items:tt(e,et.games_items),activity_sources:tt(e,et.activity_sources)}}isCatalogItemSupported(e,o){return q(e,o??this.store.state?.capabilities)}getEffectiveSystemPatch(){return this.saves.getEffectiveSystemPatch()}getEffectiveDevicePatch(e){return this.saves.getEffectiveDevicePatch(e)}getAllEffectiveDevicePatches(){return this.saves.getAllEffectiveDevicePatches()}clearPendingEntityStates(e){if(!e){for(let i of this.queuedEntityActions.values())for(let s of i.resolvers)s(!1);this.queuedEntityActions.clear(),this.activeEntityKeys.clear(),this.entityLatestSeq.clear(),this.store.pendingEntityStates.clear();return}let o=`${e}:`;for(let i of Array.from(this.store.pendingEntityStates.keys()))i.startsWith(o)&&this.store.pendingEntityStates.delete(i);for(let[i,s]of this.queuedEntityActions.entries())if(i.startsWith(o)){for(let r of s.resolvers)r(!1);this.queuedEntityActions.delete(i)}for(let i of Array.from(this.activeEntityKeys.keys()))i.startsWith(o)&&this.activeEntityKeys.delete(i);for(let i of Array.from(this.entityLatestSeq.keys()))i.startsWith(o)&&this.entityLatestSeq.delete(i)}discardDeviceBucket(e){this.saves.discardDeviceBucket(e)}enqueueDeviceTask(e,o){return this.saves.enqueueDeviceTask(e,o)}stageDeviceSetting(e,o,i,s){this.saves.stageDeviceSetting(e,o,i,s)}flushDeviceBucket(e,o){return this.saves.flushDeviceBucket(e,o)}stageSystemSetting(e,o,i,s){this.saves.stageSystemSetting(e,o,i,s)}flushSystemSettings(e){return this.saves.flushSystemSettings(e)}flushAllPendingSettings(){return this.saves.flushAllPendingSettings()}isDevicePrefManagedByGroup(e){let o=String(e||"").trim();if(!o||he.has(o))return null;let i=String(this.store.state?.config?.device_group||"custom").trim()||"custom";if(i==="custom")return null;let s=(this.store.state?.device_groups||[]).find(c=>c.id===i);if(!s)return null;let r=s.name||s.id,n=this.getPrefSpec(o),a=this.getPref(o),l=n?.group_tier??a?.group_tier??null;return l==="behavior"?r:l==="display"?s.include_display?r:null:l==="interface"?s.include_interface?r:null:pl.has(o)?s.include_display?r:null:ml.has(o)&&s.include_interface?r:null}requestRestartDevice(e){let o=this.store.activeSubentryId;if(!o||!e?.entity_id)return;let i=this.store.pageSubtitle||this.store.state?.title||this.store.t("devices.col_device"),s=this.store.t("sync.restarting_device");this.store.openConfirm({kind:"restart_device",title:this.store.t("confirm.restart_device.title",{name:i}),consequence:this.store.t("confirm.restart_device.body"),confirmLabel:this.store.t("confirm.restart_device.confirm"),danger:!0,blastRadiusCount:1,onConfirm:async()=>{this.store.activeSubentryId===o&&(e.device_command?await this.runDeviceAction(e.device_command,s):await this.espAction(e.entity_id,"press",void 0,s))}})}getPref(e){let o=this.store.state?.device_prefs;if(!o||o.length===0)return;let i=this.devicePrefsIndex.get(o);if(!i){i=new Map;for(let s of o)i.set(s.key,s);this.devicePrefsIndex.set(o,i)}return i.get(e)}getPrefs(e){let o=this.store.state?.device_prefs||[];if(!e||e.length===0)return o;let i=new Set(e);return o.filter(s=>i.has(s.key))}getPrefSpec(e){return $[e]}getSectionItems(e){return(this.store.state?.esphome?.sections||[]).find(i=>i.id===e)?.items||[]}currentEntityState(e){if(this.store.state?.speaker_volume?.entity_id===e)return this.store.state.speaker_volume.state;for(let o of this.store.state?.esphome?.sections||[])for(let i of o.items||[])if(i.entity_id===e)return i.state;return""}applyOptimisticEntity(e,o,i,s,r){let n=`${e}:${o}`,a=this.store.pendingEntityStates.get(n),l=a?a.previousValue:this.currentEntityState(o);if(this.store.pendingEntityStates.set(n,{subentryId:e,state:i,previousValue:l,seq:s,inFlightCount:r,expires:Date.now()+Nn}),this.store.state&&this.store.state.subentry_id===e&&(this.store.state.esphome?.sections||this.store.state.speaker_volume)){let c={...this.store.state};xt(c,this.store.pendingEntityStates),this.store.state=c,this.store.host.requestUpdate()}return l}scheduleOptimisticEntityExpiry(){let e=1/0;for(let s of this.store.pendingEntityStates.values())s.inFlightCount===0&&s.expires<e&&(e=s.expires);if(!Number.isFinite(e)){this.store.cancelTransientTimer("entity_optimistic_ttl");return}let o=Math.max(20,e-Date.now()),i=setTimeout(()=>{this.expireStaleOptimisticEntities()},o);this.store.registerTransientTimer("entity_optimistic_ttl",()=>{clearTimeout(i)})}expireStaleOptimisticEntities(){let e=Date.now(),o=this.store.state,i=!1;for(let[s,r]of Array.from(this.store.pendingEntityStates.entries())){if(r.inFlightCount!==0||r.expires>e)continue;this.store.pendingEntityStates.delete(s);let n=r.serverState??r.previousValue,a=s.slice(r.subentryId.length+1);if(o&&o.subentry_id===r.subentryId&&a){let l=uo(o,a,n);l!==o&&(o=l,i=!0)}}i&&o&&(this.store.state=o,this.store.host.requestUpdate()),this.scheduleOptimisticEntityExpiry()}rollbackOptimisticEntity(e,o,i){this.store.pendingEntityStates.delete(`${e}:${o}`);let s=this.store.state;if(s&&s.subentry_id===e){let r=uo(s,o,i);r!==s&&(this.store.state=r)}this.store.host.requestUpdate()}async executeEntityAction(e,o,i,s){let r=this.store.activeSubentryId;if(!r||!e)return!1;let n=`${r}:${e}`;if(o===void 0){if(this.activeEntityKeys.has(n))return!1;let u=++this.entityActionSeq;this.entityLatestSeq.set(n,u),this.activeEntityKeys.set(n,u);try{let d=await this.store.ws.runDeviceCommand(r,"esphome_entity_action",{entity_id:e,...i});return d&&this.store.host.isConnected!==!1&&this.entityLatestSeq.get(n)===u&&this.store.ingestPayload(d,!1),!0}catch(d){return b(d)||this.store.studioRevMismatch||this.store.host.isConnected!==!1&&this.store.showToast(y(d,s),!0),!1}finally{this.activeEntityKeys.get(n)===u&&this.activeEntityKeys.delete(n)}}let a=++this.entityActionSeq;this.entityLatestSeq.set(n,a);let l=this.activeEntityKeys.has(n),c=this.applyOptimisticEntity(r,e,o,a,l?2:1);if(l){let u=this.queuedEntityActions.get(n),d=u?u.resolvers:[];return new Promise(m=>{this.queuedEntityActions.set(n,{body:{...i},optimisticState:o,errorPrefix:s,seq:a,resolvers:[...d,m]})})}return this.activeEntityKeys.set(n,a),new Promise(u=>{let d={body:{...i},optimisticState:o,errorPrefix:s,seq:a,resolvers:[u]};this.drainEntityActionQueue(n,r,e,d,c,a)})}async drainEntityActionQueue(e,o,i,s,r,n){let a=s,l=r;try{for(;;){let c=this.store.pendingEntityStates.get(e);c&&(c.inFlightCount=this.queuedEntityActions.has(e)?2:1);try{let u=await this.store.ws.runDeviceCommand(o,"esphome_entity_action",{entity_id:i,...a.body});if(this.activeEntityKeys.get(e)!==n){for(let p of a.resolvers)p(!1);break}l=a.optimisticState;let d=this.store.pendingEntityStates.get(e);d&&(d.previousValue=l);let m=this.queuedEntityActions.get(e);if(m){this.queuedEntityActions.delete(e),u&&this.store.host.isConnected!==!1&&this.store.ingestPayload(u,!1);for(let p of a.resolvers)p(!0);a=m;continue}d&&d.seq===a.seq&&(d.inFlightCount=0,d.expires=Date.now()+Nn),u&&this.store.host.isConnected!==!1&&this.entityLatestSeq.get(e)===a.seq&&this.store.ingestPayload(u,!1),this.scheduleOptimisticEntityExpiry();for(let p of a.resolvers)p(!0);break}catch(u){if(b(u)||this.store.studioRevMismatch){for(let m of a.resolvers)m(!1);break}if(this.activeEntityKeys.get(e)!==n){for(let m of a.resolvers)m(!1);break}let d=this.queuedEntityActions.get(e);if(d){this.queuedEntityActions.delete(e);for(let m of a.resolvers)m(!1);a=d;continue}if(this.entityLatestSeq.get(e)===a.seq){let m=this.store.pendingEntityStates.get(e),p=m?m.previousValue:l;this.store.host.isConnected!==!1?(this.rollbackOptimisticEntity(o,i,p),this.store.showToast(y(u,a.errorPrefix),!0)):this.store.pendingEntityStates.delete(e)}for(let m of a.resolvers)m(!1);break}}}finally{this.activeEntityKeys.get(e)===n&&this.activeEntityKeys.delete(e)}}async espAction(e,o,i,s){let r=await this.executeEntityAction(e,i,{action:o},"Device action failed");return r&&(s?this.store.showToast(s):i!==void 0&&this.store.showSavedToast()),r}async espSelect(e,o){await this.executeEntityAction(e,o,{option:o},"Could not update option")&&this.store.showSavedToast()}async espNumber(e,o){Number.isFinite(o)&&await this.executeEntityAction(e,String(o),{level:o},"Could not update level")&&this.store.showSavedToast()}isDeviceActionPending(e){let o=this.store.activeSubentryId,i=String(e||"").trim().toLowerCase();return!o||!i?!1:this.pendingDeviceActions.has(`${o}:${i}`)}async runDeviceAction(e,o){let i=this.store.activeSubentryId,s=String(e||"").trim().toLowerCase();if(!i||!s)return!1;if(!ul.has(s))return this.store.showToast(this.store.t("dev_actions.unsupported_action",{action:s}),!0),!1;let r=`${i}:${s}`;if(this.pendingDeviceActions.has(r))return!1;this.pendingDeviceActions.add(r),this.store.host.requestUpdate();try{let n=await this.store.ws.runDeviceCommand(i,"device_action",{action:s});return n&&this.store.activeSubentryId===i&&this.store.ingestPayload(n,!1),o&&this.store.showToast(o),!0}catch(n){return b(n)||this.store.studioRevMismatch||this.store.showToast(y(n,this.store.t("dev_actions.action_failed")),!0),!1}finally{this.pendingDeviceActions.delete(r),this.store.host.requestUpdate()}}async triggerHeaderFirmwareUpdate(){let e=this.store.state?.live?.fw_update_entity||"";e&&await this.espAction(e,"install")&&this.store.showToast(this.store.t("dev_actions.firmware_update_started"))}getEnabledAreaCategories(){return this.tokenLists.area_categories.getEnabled()}toggleAreaCategoryToken(e,o){this.tokenLists.area_categories.toggle(e,o)}moveAreaCategoryToken(e,o){this.tokenLists.area_categories.move(e,o)}reorderAreaCategories(e,o){this.tokenLists.area_categories.reorder(e,o)}stageAreaPinnedEntitiesMap(e,o){let i=String(e||"").trim();if(!i)return;let s=this.store.state?.system_config?.area_pinned_entities||{},r={};for(let[a,l]of Object.entries(s))Array.isArray(l)&&l.length>0&&(r[a]=[...l]);let n=Array.from(new Set(o.map(a=>String(a||"").trim()).filter(Boolean))).slice(0,T.area_pinned_entities_max);n.length>0?r[i]=n:delete r[i],this.stageSystemSetting("area_pinned_entities",r)}addAreaPinnedEntity(e,o){let i=String(o||"").trim();if(!e||!i)return;let s=this.store.state?.system_config?.area_pinned_entities?.[e]||[];s.includes(i)||s.length>=T.area_pinned_entities_max||(this.store.pendingPinnedAreaEntityId="",this.stageAreaPinnedEntitiesMap(e,[...s,i]))}removeAreaPinnedEntity(e,o){let i=this.store.state?.system_config?.area_pinned_entities?.[e]||[];if(o<0||o>=i.length)return;let s=i.filter((r,n)=>n!==o);this.stageAreaPinnedEntitiesMap(e,s)}reorderAreaPinnedEntities(e,o,i){let s=this.store.state?.system_config?.area_pinned_entities?.[e]||[];if(o<0||i<0||o>=s.length||i>=s.length||o===i)return;let r=[...s],[n]=r.splice(o,1);n!==void 0&&(r.splice(i,0,n),this.stageAreaPinnedEntitiesMap(e,r))}getEnabledHomeCategories(){return this.tokenLists.home_categories.getEnabled()}toggleHomeCategoryToken(e,o){this.tokenLists.home_categories.toggle(e,o)}moveHomeCategoryToken(e,o){this.tokenLists.home_categories.move(e,o)}reorderHomeCategories(e,o){this.tokenLists.home_categories.reorder(e,o)}getEnabledToolsItems(){return this.tokenLists.tools_items.getEnabled()}toggleToolItemToken(e,o){this.tokenLists.tools_items.toggle(e,o)}moveToolItemToken(e,o){this.tokenLists.tools_items.move(e,o)}reorderToolsItems(e,o){this.tokenLists.tools_items.reorder(e,o)}getEnabledGamesItems(){return this.tokenLists.games_items.getEnabled()}toggleGameItemToken(e,o){this.tokenLists.games_items.toggle(e,o)}moveGameItemToken(e,o){this.tokenLists.games_items.move(e,o)}reorderGamesItems(e,o){this.tokenLists.games_items.reorder(e,o)}getEnabledActivitySources(){return this.tokenLists.activity_sources.getEnabled()}toggleActivitySource(e,o){this.tokenLists.activity_sources.toggle(e,o)}reorderActivitySources(e,o){this.tokenLists.activity_sources.reorder(e,o)}getSystemBroadcastSpeakers(){return Ct(this.store)}getBroadcastSpeakers(){return mo(this.store)}toggleBroadcastSpeaker(e,o){Kr(this.store,e,o)}reorderBroadcastSpeakers(e,o){Wr(this.store,e,o)}getSystemCameraEntities(){return At(this.store)}getVisibleCameras(){return me(this.store)}toggleVisibleCamera(e,o){jr(this.store,e,o)}reorderVisibleCameras(e,o){Yr(this.store,e,o)}getCarouselCameras(){return ho(this.store)}toggleCarouselCamera(e,o){Xr(this.store,e,o)}reorderCarouselCameras(e,o){Zr(this.store,e,o)}getPinnedCamera(){return bi(this.store)}setPinnedCamera(e){wi(this.store,e)}getDockItems(){let e=this.store.state?.config?.dock_items;return e==null?wo():So(e,!0)}getPinnedItems(){let e=this.store.state?.config?.pinned_items;return e==null?[]:So(e,!1)}getPinnedPageTitles(){return Be(this.store.state?.config?.pinned_page_titles)}savePinnedPageTitles(e){Dn(this.store,e)}savePinnedGridState(e,o){ot(this.store,e,o)}deletePinnedPage(e){Rn(this.store,e)}duplicatePinnedTile(e){In(this.store,e)}reorderPinnedPage(e,o){En(this.store,e,o)}movePinnedTileToPage(e,o){return On(this.store,e,o)}async copyPinnedFromDevice(e){let o=this.store.activeSubentryId,i=String(e||"").trim();if(!o||!i||i===o)return!1;let s=this.store.state?.system_devices?.find(n=>n.subentry_id===i)?.title||i;await this.flushDeviceBucket(o);let r=this.store.getKnownDeviceConfigRev(o);try{let n=await this.store.ws.runDeviceCommand(o,"copy_pinned_from_device",{source_subentry_id:i,...r>0?{expected_config_rev:r}:{}});if(this.store.host.isConnected===!1)return!0;this.store.activeSubentryId===o&&(this.store.pinnedActivePage=0,this.store.pinnedExtraPages=0,this.store.pinnedSelectedIndex=null,n&&this.store.ingestPayload(n,!1));let a=this.store.t("dialogs.pinned_copied_status",{device:s});return this.store.announcePolite(a),this.store.showToast(a),!0}catch(n){return b(n)||this.store.studioRevMismatch?!1:P(n)?(await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0),!1):(this.store.showToast(y(n,this.store.t("dialogs.pinned_copy_failed")),!0),!1)}}moveShortcutItem(e,o,i){this.reorderShortcutItems(e,o,o+i)}reorderShortcutItems(e,o,i){let s=e==="dock_items"?this.getDockItems():this.getPinnedItems();if(o<0||i<0||o>=s.length||i>=s.length||o===i)return;let r=s.map(a=>({...a})),[n]=r.splice(o,1);n&&(r.splice(i,0,n),this.stageDeviceSetting(e,r))}removeShortcutItem(e,o){let i=e==="dock_items"?this.getDockItems():this.getPinnedItems();if(o<0||o>=i.length)return;let s=i.filter((r,n)=>n!==o).map(r=>({...r}));this.stageDeviceSetting(e,s)}resetDockItemsToDefault(){this.stageDeviceSetting("dock_items",wo()),this.store.showToast(this.store.t("dev_interface.dock_restored"))}requestResetDockItems(){let e=this.store.activeSubentryId;e&&this.store.openConfirm({kind:"reset_dock",title:this.store.t("confirm.reset_dock.title"),consequence:this.store.t("confirm.reset_dock.body"),confirmLabel:this.store.t("confirm.reset_dock.confirm"),danger:!0,blastRadiusCount:1,onConfirm:()=>{this.store.activeSubentryId===e&&this.resetDockItemsToDefault()}})}toggleNativeDockApp(e,o){let i=String(e||"").trim().toLowerCase();if(!Ie.includes(i))return;let s=this.getDockItems().map(r=>({...r}));if(!o){let r=s.filter(n=>!(n.kind==="route"&&n.target===i));this.stageDeviceSetting("dock_items",r);return}if(!s.some(r=>r.kind==="route"&&r.target===i)){if(s.length>=Ge){this.store.showToast(this.store.t("dev_interface.dock_max_shortcuts",{max:Ge}),!0);return}s.push({kind:"route",target:i,action:"",label:"",icon:"",confirm:!1,badge_style:"",accent:""}),this.stageDeviceSetting("dock_items",s)}}openAppConfigModal(e){this.store.modalError="",this.store.returnToPinnedModal=!1,this.store.shortcutModal.open&&(this.store.shortcutModal={...this.store.shortcutModal,open:!1}),e==="pinned"&&(this.store.pinnedActivePage=0,this.store.pinnedExtraPages=0,this.store.pinnedSelectedIndex=null),this.store.appConfigModal={open:!0,app:e},this.store.host.requestUpdate()}closeAppConfigModal(){this.store.modalError="",this.store.cancelTransientTimer("pinned_grid_drag"),this.store.appConfigModal={open:!1,app:null},this.store.pinnedExtraPages=0,this.store.pinnedSelectedIndex=null,this.store.host.requestUpdate()}openShortcutModal(e,o=null,i=null){Ln(this.store,e,o,i)}closeShortcutModal(){this.store.modalError="",this.store.cancelTransientTimer("shortcut_icon_search"),this.store.pinnedExtraPagesBeforeShortcutModal!==null&&(this.store.pinnedExtraPages=this.store.pinnedExtraPagesBeforeShortcutModal,this.store.pinnedExtraPagesBeforeShortcutModal=null);let e=this.store.returnToPinnedModal;this.store.returnToPinnedModal=!1,this.store.shortcutModal={...this.store.shortcutModal,open:!1},e&&(this.store.appConfigModal={open:!0,app:"pinned"}),this.store.host.requestUpdate()}saveShortcutModal(){Bn(this.store)}applyDeviceCustomColor(e,o=!0){_e(e)&&(this.stageDeviceSetting("device_custom_color",e.toUpperCase()),o&&this.stageDeviceSetting("accent_color","Custom"))}deleteCustomColor(e){let o=e.toUpperCase(),i=(this.store.state?.system_config?.custom_colors||[]).filter(s=>s.hex.toUpperCase()!==o);this.stageSystemSetting("custom_colors",i)}openPhotoUploadModal(e){nn(this.store,e)}closePhotoUploadModal(){an(this.store)}stageUploadFiles(e){ln(this.store,e)}removeStagedUpload(e){dn(this.store,e)}async uploadAllStagedPhotos(){await cn(this.store)}openPhotoEditModal(e){un(this.store,e)}closePhotoEditModal(){pn(this.store)}async savePhotoEditModal(){await mn(this.store)}async createPhotoCollection(e){return xi(this.store,e)}async createUploadCollection(){return Ci(this.store)}async renamePhotoCollection(e,o){await hn(this.store,e,o)}requestDeletePhotoCollection(e,o){gn(this.store,e,o)}async deletePhoto(e){await Ai(this.store,e)}requestDeletePhoto(e,o){_n(this.store,e,o)}async bulkUpdatePhotos(e){await Ti(this.store,e)}requestBulkDeletePhotos(){fn(this.store)}openMediaImportModal(){vn(this.store)}closeMediaImportModal(){yn(this.store)}async browseMediaFolder(e,o){await Pi(this.store,e,o)}async importSelectedMedia(){await bn(this.store)}async loadPhotosPage(e=!1){await Qe(this.store,e)}async loadPhotoPickerPage(e=!1){await ki(this.store,e)}async resolvePhotoMetaByIds(e){await on(this.store,e)}openPhotoPickerModal(e,o){wn(this.store,e,o)}closePhotoPickerModal(){Sn(this.store)}async applyPhotoPickerModal(){await kn(this.store)}async setDevicePhotoPool(e,o){return Dt(this.store,e,o)}async setWallpaperRotation(e){let o=this.store.state?.config||{},i=Math.max(0,Math.round(Number(e)||0)),s=String(o.wallpaper_mode||"off");await Dt(this.store,{target:"wallpaper",mode:s,sourceId:String(o.wallpaper_source||""),collectionId:String(o.wallpaper_collection||""),photoIds:Array.isArray(o.wallpaper_favorites)?o.wallpaper_favorites:[],cycleMinutes:i})}async setScreensaverRotation(e,o){let i=this.store.state?.config||{},s=Math.max(0,Math.round(Number(e)||0)),r=String(i.screensaver_photo_mode||"off");await Dt(this.store,{target:"screensaver",mode:r,sourceId:String(i.screensaver_photo_source||""),collectionId:String(i.screensaver_photo_collection||""),photoIds:Array.isArray(i.screensaver_photo_ids)?i.screensaver_photo_ids:[],cycleMinutes:s,shuffle:o!==void 0?o:!!i.screensaver_shuffle})}updateStringListRow(e,o,i){Br(this.store,e,o,i)}addStringListRow(e,o="",i){Nr(this.store,e,o,i)}removeStringListRow(e,o){Ur(this.store,e,o)}moveStringListRow(e,o,i){yi(this.store,e,o,o+i)}reorderStringListRows(e,o,i){yi(this.store,e,o,i)}addVolumeOverrideRow(){zr(this.store)}updateVolumeOverrideRow(e,o,i){Fr(this.store,e,o,i)}removeVolumeOverrideRow(e){$r(this.store,e)}addRemoteGroupRow(){Hr(this.store)}updateRemoteGroupField(e,o,i){qr(this.store,e,o,i)}toggleRemoteInGroup(e,o){Gr(this.store,e,o)}removeRemoteGroupRow(e){Vr(this.store,e)}clearCameraPreviewCache(){this.cameraPreviewCache.clear()}async previewCamera(e,o=!1){let i=String(e||"").trim();if(!i){this.closeCameraPreview();return}let s=Date.now(),r=this.cameraPreviewCache.get(i);if(!o&&r&&r.expiresAtMs>s){this.store.activeCameraPreviewEntity=i,this.store.cameraPreviewUrl=r.url,this.store.host.requestUpdate();return}try{let n=await this.store.ws.mintCameraPreviewUrl(i),a=Math.max(30,Number(n.expires_in||600)-30);this.cameraPreviewCache.set(i,{url:n.preview_url,expiresAtMs:s+a*1e3});let l=n.preview_url.includes("?")?"&":"?";this.store.activeCameraPreviewEntity=i,this.store.cameraPreviewUrl=o?`${n.preview_url}${l}_ts=${s}`:n.preview_url,this.store.host.requestUpdate()}catch(n){if(b(n)||this.store.studioRevMismatch)return;this.store.showToast(y(n,this.store.t("cameras.preview_load_failed")),!0)}}closeCameraPreview(){this.store.activeCameraPreviewEntity="",this.store.cameraPreviewUrl="",this.store.host.requestUpdate()}async testDoorbellSpeaker(){let o=(this.store.state?.system_config?.camera_entities||[]).map(s=>String(s||"").trim()).filter(Boolean)[0];if(!o){this.store.showToast(this.store.t("tools.doorbell_add_camera_first"),!0);return}if(!this.store.doorbellTestSubentryId){this.store.showToast(this.store.t("tools.doorbell_choose_device"),!0);return}let i=this.store.doorbellTestReply.trim()||"Testing Latter doorbell audio.";await this.store.runGuardedCommand("test_doorbell_speaker",async()=>{await this.flushSystemSettings();try{let s=await this.store.ws.runSystemCommand("test_doorbell_speaker",{subentry_id:this.store.doorbellTestSubentryId,camera_entity:o,message:i},this.store.activeSubentryId||null);s&&this.store.ingestPayload(s,!1),this.store.showToast(this.store.t("tools.doorbell_test_played"))}catch(s){if(b(s)||this.store.studioRevMismatch)return;this.store.showToast(y(s,this.store.t("tools.doorbell_test_failed")),!0)}})}};var hl={games_items:nt,tools_items:rt},gl=new Set(Ve),_l=new Set(Ke);function it(t){return String(t||"").split(",").map(e=>e.trim()).filter(Boolean)}var xo=class{store;batchPillDrafts=new Map;batchBusy=!1;constructor(e){this.store=e}get batchDraft(){return this.store.batchDraft}get batchDraftCount(){let e=new Set(this.store.batchDraft.keys());for(let[o,i]of this.batchPillDrafts.entries())Object.keys(i).length>0&&e.add(o);return e.size}get hasBatchDraft(){return this.batchDraftCount>0}resolvedBatchTargetId(){let e=this.store.batchTargetFilter||"all";return e.startsWith("group:")?e.slice(6):e}setBatchTargetFilter(e){let o=String(e||"all").trim()||"all";this.store.batchTargetFilter!==o&&(this.store.batchTargetFilter=o,this.resetBatchDraft())}matchingBatchDevices(){let e=this.store.batchTargetFilter||"all";return(this.store.state?.system_devices||[]).filter(i=>i.kind!=="ble_tag").filter(i=>{if(e==="all")return!0;if(e==="online")return!!i.is_online;if(e==="roaming")return!!i.is_roaming;if(e==="stationary")return!i.is_roaming;let s=e.startsWith("group:")?e.slice(6):e;return(i.device_group||"custom")===s})}filteredControlTargets(e){let o=this.store.batchTargetFilter||"all";return(e.targets||[]).filter(i=>{if(o==="all")return!0;if(o==="online")return!!i.is_online;if(o==="roaming")return!!i.is_roaming;if(o==="stationary")return!i.is_roaming;let s=o.startsWith("group:")?o.slice(6):o;return(i.device_group||"custom")===s})}getEffectiveBatchValue(e){let o=e.pref_key||"";if(o&&this.store.batchDraft.has(o)){let n=this.store.batchDraft.get(o);return{value:e.domain==="switch"?n?"on":"off":String(n??""),mixed:!1,staged:!0}}let i=this.filteredControlTargets(e),s=i[0];return s?new Set(i.map(n=>String(n.state??""))).size>1?{value:String(s.state??""),mixed:!0,staged:!1}:{value:String(s.state??""),mixed:!1,staged:!1}:{value:String(e.state??""),mixed:!1,staged:!1}}applyTokenDeltasToCsv(e,o,i){let s=it(e),r=new Set(s);for(let[u,d]of Object.entries(o))d?r.add(u):r.delete(u);let n=s.filter(u=>r.has(u)),a=new Set(n),l=i.filter(u=>r.has(u)&&!a.has(u)),c=Array.from(r).filter(u=>!a.has(u)&&!l.includes(u));return[...n,...l,...c].join(",")}targetDeviceCaps(e){let i=(this.store.state?.system_devices||[]).find(s=>!!(e.device_slug&&s.device_slug===e.device_slug));if(i)return{...i.is_round!==void 0?{is_round:i.is_round}:{},...i.has_imu!==void 0?{has_imu:i.has_imu}:{},has_battery:i.has_battery,has_ble_beacon:i.has_ble,is_roaming_device:i.is_roaming,...i.hw_jpeg!==void 0?{hw_jpeg:i.hw_jpeg}:{}}}pillCatalogMap(e){let o=hl[e];return o?new Map(o.map(i=>[i.token,i])):null}getEffectiveBatchPillStates(e){let o=e.pref_key||"",i=e.options||[],s=e.option_labels||{},r=this.filteredControlTargets(e),n=o&&this.batchPillDrafts.get(o)||{},a=o&&this.store.batchDraft.has(o)?String(this.store.batchDraft.get(o)??""):null,l=this.pillCatalogMap(o),c=l?r.map(d=>({target:d,caps:this.targetDeviceCaps(d)})):null,u=[];for(let d of i){let m=l?.get(d),p=r;if(m?.capability&&c&&c.length>0&&(p=c.filter(f=>q(m,f.caps)).map(f=>f.target),p.length===0))continue;let h=s[d]||d;if(a!==null){let f=new Set(it(a));u.push({token:d,label:h,state:f.has(d)?"on":"off",staged:!0});continue}if(d in n){u.push({token:d,label:h,state:n[d]?"on":"off",staged:!0});continue}if(p.length===0){u.push({token:d,label:h,state:"off",staged:!1});continue}let g=0;for(let f of p)it(f.state).includes(d)&&(g+=1);let _=g===0?"off":g===p.length?"on":"mixed";u.push({token:d,label:h,state:_,staged:!1})}return u}stageBatchSetting(e,o){let i=String(e||"").trim();if(!i)return;this.batchPillDrafts.delete(i),this.store.batchDraft.set(i,o);let s=Qt[i];s&&String(o??"")!=="Custom"&&this.store.batchDraft.delete(s.cutoffKey),this.store.host.requestUpdate()}stageBatchColor(e,o){let i=String(o||"").trim().toUpperCase();!e.pref_key||!_e(i)||(this.store.batchDraft.set(e.pref_key,i),this.store.batchDraft.set("accent_color","Custom"),this.store.host.requestUpdate())}stageBatchPillToggle(e,o,i){let s=e.pref_key||"",r=String(o||"").trim();if(!s||!r)return;let a=this.getEffectiveBatchPillStates(e).find(f=>f.token===r),l=i!==void 0?!!i:a?.state!=="on",c=this.filteredControlTargets(e),u=e.options||[],d={...this.batchPillDrafts.get(s)||{}};if(this.store.batchDraft.has(s)){let f=new Set(it(String(this.store.batchDraft.get(s)??"")));for(let w of u)d[w]=f.has(w);this.store.batchDraft.delete(s)}let m={...d,[r]:l},p=this.pillCatalogMap(s),h=p?.get(r),g=e.min??0;if(!l&&g>0&&c.length>0&&c.some(w=>{let v=it(this.applyTokenDeltasToCsv(w.state,m,u));if(v.length<g)return!0;if(!p)return!1;let x=this.targetDeviceCaps(w);return h&&!q(h,x)?!1:v.filter(k=>{let A=p.get(k);return A?q(A,x):!0}).length<g})){let w=s==="tools_items"?"common.keep_one_tool_enabled":s==="games_items"?"common.keep_one_game_enabled":"common.keep_one_category_enabled";this.store.showToast(this.store.t(w),!0);return}let _=h?.capability&&c.length>0?c.filter(f=>q(h,this.targetDeviceCaps(f))):c;_.length>0&&_.every(f=>it(f.state).includes(r)===l)&&delete m[r],Object.keys(m).length===0?this.batchPillDrafts.delete(s):this.batchPillDrafts.set(s,m),this.store.host.requestUpdate()}resetBatchDraft(){this.store.batchDraft.clear(),this.batchPillDrafts.clear(),this.store.host.requestUpdate()}keyGroupTier(e){if(he.has(e))return null;let o=this.store.entity.getPrefSpec(e);return o?o.group_tier==="behavior"||o.group_tier==="display"||o.group_tier==="interface"?o.group_tier:null:gl.has(e)?"display":_l.has(e)?"interface":null}previewBatchDetachmentCount(){if(!this.hasBatchDraft)return 0;let e=new Set;for(let r of this.store.batchDraft.keys())e.add(r);for(let[r,n]of this.batchPillDrafts.entries())Object.keys(n).length>0&&e.add(r);let o=[];for(let r of e){let n=this.keyGroupTier(r);n&&o.push({key:r,tier:n})}if(o.length===0)return 0;let i=new Map((this.store.state?.device_groups||[]).map(r=>[r.id,r])),s=0;for(let r of this.matchingBatchDevices()){let n=r.device_group||"custom";if(!n||n==="custom")continue;let a=i.get(n);o.some(({tier:c})=>c==="behavior"?!0:c==="display"?!!a?.include_display:!!a?.include_interface)&&(s+=1)}return s}requestApplyBatchDraft(){if(!this.hasBatchDraft||this.batchBusy)return;let e=this.matchingBatchDevices();if(e.length===0){this.store.showToast(this.store.t("batch.no_targets"),!0);return}if(e.length===1){this.applyBatchDraft();return}let o=e.length,i=this.batchDraftCount,s=new Map((this.store.state?.system_controls||[]).filter(c=>!!c.pref_key).map(c=>[c.pref_key,c])),r=new Set(this.store.batchDraft.keys());for(let[c,u]of this.batchPillDrafts.entries())Object.keys(u).length>0&&r.add(c);let n=Array.from(r,c=>{let u=s.get(c);return this.store.tPrefLabel(c,u?.name)}),a=i===1?this.store.t("confirm.apply_batch.body_one",{count:o}):this.store.t("confirm.apply_batch.body_many",{settingCount:i,count:o}),l=n.length>0?` ${this.store.t("confirm.apply_batch.settings_list",{settings:n.join(", ")})}`:"";this.store.openConfirm({kind:"apply_batch",title:this.store.t("confirm.apply_batch.title",{count:o}),consequence:`${a}${l}`,confirmLabel:this.store.t("confirm.apply_batch.confirm"),danger:!1,blastRadiusCount:o,onConfirm:async()=>{await this.applyBatchDraft()}})}async applyBatchDraft(){if(!this.hasBatchDraft||this.batchBusy)return;let e=this.matchingBatchDevices();if(e.length===0){this.store.showToast(this.store.t("batch.no_targets"),!0);return}let o=new Map,i=new Map;for(let a of e)i.set(a.device_slug,a.subentry_id),a.device_group&&a.device_group!=="custom"&&o.set(a.subentry_id,{title:a.title,group:a.device_group});let s=Object.fromEntries(this.store.batchDraft.entries()),r=new Map,n=this.store.state?.system_controls||[];for(let[a,l]of this.batchPillDrafts.entries()){if(Object.keys(l).length===0)continue;let c=n.find(g=>g.pref_key===a),u=c?.options||[],d=c?this.filteredControlTargets(c):[];if(d.length===0)continue;let m=[];for(let g of d){let _=(g.device_slug?i.get(g.device_slug):"")||"",f=this.applyTokenDeltasToCsv(g.state,l,u);_&&m.push({subentryId:_,csv:f})}let p=m[0];if(!p)continue;if(new Set(m.map(g=>g.csv)).size===1)s[a]=p.csv;else for(let g of m){let _=r.get(g.subentryId)||{};_[a]=g.csv,r.set(g.subentryId,_)}}this.batchBusy=!0,this.store.host.requestUpdate();try{await this.store.entity.flushAllPendingSettings();let a=null;if(Object.keys(s).length>0||r.size>0){let d={target:this.store.batchTargetFilter||"all"};Object.keys(s).length>0&&(d.config=s),r.size>0&&(d.per_device_patches=Object.fromEntries(r.entries()));let m=this.store.state?.system_config_rev??0;if(m>0&&(d.expected_config_rev=m),a=await this.store.ws.runSystemCommand("apply_batch_device_setting",d,this.store.activeSubentryId||null),a&&Array.isArray(a.system_devices))for(let p of a.system_devices)p.subentry_id&&typeof p.device_config_rev=="number"&&p.device_config_rev>0&&this.store.recordKnownDeviceConfigRev(p.subentry_id,p.device_config_rev)}this.store.batchDraft.clear(),this.batchPillDrafts.clear(),a&&this.store.ingestPayload(a,!1);let l=this.store.state?.system_devices||[],c=[];for(let[d,m]of o.entries()){let p=l.find(h=>h.subentry_id===d);p&&p.device_group==="custom"&&m.group!=="custom"&&c.push(m.title)}let u=c[0];if(c.length===1&&u!==void 0)this.store.showToast(this.store.t("groups.detached_toast",{title:u}));else if(c.length>1)this.store.showToast(this.store.t("groups.detached_many_toast",{count:c.length}));else{let d=e.length;this.store.showToast(d===1?this.store.t("batch.applied_to_one"):this.store.t("batch.applied_to_n",{count:d}))}}catch(a){if(b(a)||this.store.studioRevMismatch)return;P(a)?(await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0)):this.store.showToast(y(a,this.store.t("batch.apply_failed")),!0)}finally{this.batchBusy=!1,this.store.host.requestUpdate()}}async applyBatchCopyFromDevice(e,o){if(!e||!o.length){this.store.showToast(this.store.t("batch.choose_template_first"),!0);return}try{await this.store.entity.flushAllPendingSettings();let i=this.store.state?.system_config_rev??0,s=await this.store.ws.runSystemCommand("apply_batch_device_setting",{target:this.store.batchTargetFilter||"all",source_subentry_id:e,copy_keys:o,...i>0?{expected_config_rev:i}:{}},this.store.activeSubentryId||null);s&&this.store.ingestPayload(s,!1),this.store.showToast(this.store.t("batch.copy_pushed"))}catch(i){if(b(i)||this.store.studioRevMismatch)return;if(P(i)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(i,this.store.t("batch.copy_failed")),!0)}}};function fl(t){return t.trim().slice(0,T.device_group_name_max_len).toLowerCase().replace(/[^a-z0-9]+/g,"_").replace(/^_+|_+$/g,"").slice(0,T.device_group_id_max_len)}var Co=class{store;batch;pendingGroupBaselinePatches=new Map;groupBaselineChains=new Map;calibratingAllIlluminance=!1;calibratingIlluminanceAreas=new Set;constructor(e){this.store=e,this.batch=new xo(e)}get batchPillDrafts(){return this.batch.batchPillDrafts}get batchBusy(){return this.batch.batchBusy}set batchBusy(e){this.batch.batchBusy=e}get batchDraft(){return this.batch.batchDraft}get batchDraftCount(){return this.batch.batchDraftCount}get hasBatchDraft(){return this.batch.hasBatchDraft}isCalibratingIlluminance(e){return _i(this,e)}toggleNewGroupForm(e){let o=e!==void 0?!!e:!this.store.newGroupFormOpen;this.store.newGroupFormOpen=o,o||(this.store.newGroupName="",this.store.newGroupDesc="",this.store.newGroupSourceSubentryId="",this.store.newGroupIncludeDisplay=!1,this.store.newGroupIncludeInterface=!1,this.store.clearFieldError("new-group-name")),this.store.host.requestUpdate(),o&&typeof globalThis.requestAnimationFrame=="function"&&globalThis.requestAnimationFrame(()=>{let s=(this.store.host.renderRoot||this.store.host.shadowRoot)?.getElementById("new-group-name");if(s&&typeof s.focus=="function")try{s.focus({preventScroll:!0})}catch{s.focus()}})}async createDeviceGroup(){let e=this.store.newGroupName.trim(),o=this.store.newGroupDesc.trim(),i=this.store.newGroupSourceSubentryId.trim();if(!e){let s=this.store.t("groups.enter_name_error");this.store.setFieldError("new-group-name",s),this.store.showToast(s,!0);return}this.store.clearFieldError("new-group-name"),await this.store.runGuardedCommand("create_device_group",async()=>{try{await this.store.entity.flushAllPendingSettings();let s={name:e,description:o};i&&(s.source_subentry_id=i),this.store.newGroupIncludeDisplay&&(s.include_display=!0),this.store.newGroupIncludeInterface&&(s.include_interface=!0);let r=this.store.state?.system_config_rev??0;r>0&&(s.expected_config_rev=r);let n=await this.store.ws.runSystemCommand("create_device_group",s,this.store.activeSubentryId||null),a=fl(e)||"group";this.store.newGroupFormOpen=!1,this.store.newGroupName="",this.store.newGroupDesc="",this.store.newGroupSourceSubentryId="",this.store.newGroupIncludeDisplay=!1,this.store.newGroupIncludeInterface=!1,this.store.openGroupIds.add(a),n&&this.store.ingestPayload(n,!1),this.store.showToast(this.store.t("groups.created_toast",{name:e}))}catch(s){if(b(s)||this.store.studioRevMismatch)return;if(P(s)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(s,this.store.t("groups.create_failed")),!0)}})}openSaveGroupModal(){if(!this.store.activeSubentryId)return;this.store.modalError="";let e=this.store.state?.title||"";this.store.saveGroupModal={open:!0,subentryId:this.store.activeSubentryId,name:"",description:e?this.store.t("groups.saved_from_device",{device:e}):"",includeDisplay:!1,includeInterface:!1,busy:!1},this.store.host.requestUpdate()}closeSaveGroupModal(){this.store.modalError="",this.store.saveGroupModal={...this.store.saveGroupModal,open:!1,busy:!1},this.store.host.requestUpdate()}async confirmSaveGroupModal(){if(this.store.saveGroupModal.busy)return;let e=this.store.saveGroupModal.name.trim(),o=this.store.saveGroupModal.description.trim(),i=this.store.saveGroupModal.subentryId||this.store.activeSubentryId,s=!!this.store.saveGroupModal.includeDisplay,r=!!this.store.saveGroupModal.includeInterface;if(!e){this.store.showToast(this.store.t("groups.enter_name_error"),!0);return}if(!i){this.store.showToast(this.store.t("groups.choose_device_first"),!0);return}this.store.saveGroupModal={...this.store.saveGroupModal,busy:!0},this.store.host.requestUpdate();try{await this.store.entity.flushAllPendingSettings();let n={name:e,description:o,source_subentry_id:i,assign_source:!0};s&&(n.include_display=!0),r&&(n.include_interface=!0);let a=this.store.state?.system_config_rev??0;a>0&&(n.expected_config_rev=a);let l=await this.store.ws.runSystemCommand("create_device_group",n,this.store.activeSubentryId||null);this.store.modalError="",this.store.saveGroupModal={open:!1,subentryId:"",name:"",description:"",includeDisplay:!1,includeInterface:!1,busy:!1},l?this.store.ingestPayload(l,!1):this.store.host.requestUpdate(),this.store.showToast(this.store.t("groups.saved_custom_toast",{name:e}))}catch(n){if(this.store.saveGroupModal={...this.store.saveGroupModal,busy:!1},this.store.host.requestUpdate(),b(n)||this.store.studioRevMismatch)return;if(P(n)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(n,this.store.t("groups.save_custom_failed")),!0)}}async deleteDeviceGroup(e){let o=String(e||"").trim();if(o)try{await this.store.entity.flushAllPendingSettings();let i=this.store.state?.system_config_rev??0,s=await this.store.ws.runSystemCommand("delete_device_group",{group_id:o,...i>0?{expected_config_rev:i}:{}},this.store.activeSubentryId||null);this.store.openGroupIds.delete(o),this.store.groupCopySourceDrafts.delete(o),this.store.batchTargetFilter===`group:${o}`&&(this.store.batchTargetFilter="all",this.resetBatchDraft()),s&&this.store.ingestPayload(s,!1),this.store.showToast(this.store.t("groups.deleted_toast"))}catch(i){if(b(i)||this.store.studioRevMismatch)return;if(P(i)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(i,this.store.t("groups.delete_failed")),!0)}}requestDeleteDeviceGroup(e,o,i){let s=String(e||"").trim();if(!s)return;let r=this.store.state?.device_groups?.find(l=>l.id===s),n=o||r?.name||s,a=i??(this.store.state?.system_devices||[]).filter(l=>l.kind!=="ble_tag"&&l.device_group===s).length;this.store.openConfirm({kind:"delete_group",title:this.store.t("confirm.delete_group.title",{name:n}),consequence:this.store.t("confirm.delete_group.body"),confirmLabel:this.store.t("confirm.delete_group.confirm"),danger:!0,blastRadiusCount:a>0?a:null,onConfirm:async()=>{await this.deleteDeviceGroup(s)}})}async resetDeviceGroupPreset(e,o){let i=String(e||"").trim();if(!i)return;let s=this.store.state?.device_groups?.find(n=>n.id===i),r=o||s?.name||i;try{await this.store.entity.flushAllPendingSettings();let n=this.store.state?.system_config_rev??0,a=await this.store.ws.runSystemCommand("update_group_baseline",{group_id:i,reset_to_default:!0,...n>0?{expected_config_rev:n}:{}},this.store.activeSubentryId||null);a&&this.store.ingestPayload(a,!1),this.store.showToast(this.store.t("groups.reset_preset_toast",{name:r}))}catch(n){if(b(n)||this.store.studioRevMismatch)return;if(P(n)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(n,this.store.t("groups.reset_preset_failed")),!0)}}requestResetDeviceGroup(e,o,i){let s=String(e||"").trim();if(!s)return;let r=this.store.state?.device_groups?.find(l=>l.id===s),n=o||r?.name||s,a=i??(this.store.state?.system_devices||[]).filter(l=>l.kind!=="ble_tag"&&l.device_group===s).length;this.store.openConfirm({kind:"reset_group",title:this.store.t("confirm.reset_group.title",{name:n}),consequence:this.store.t("confirm.reset_group.body"),confirmLabel:this.store.t("confirm.reset_group.confirm"),danger:!1,blastRadiusCount:a>0?a:null,onConfirm:async()=>{await this.resetDeviceGroupPreset(s,n)}})}updateGroupBaseline(e,o){let i=String(e||"").trim();if(!i||!o||Object.keys(o).length===0)return Promise.resolve();this.store.patchState(a=>({...a,device_groups:(a.device_groups||[]).map(l=>l.id===i?{...l,device_config:{...l.device_config||{},...o}}:l)}));let s=this.pendingGroupBaselinePatches.get(i)||{};Object.assign(s,o),this.pendingGroupBaselinePatches.set(i,s);let r=this.groupBaselineChains.get(i);if(r)return r;let n=(async()=>{try{for(;this.pendingGroupBaselinePatches.has(i);){let a=this.pendingGroupBaselinePatches.get(i);if(this.pendingGroupBaselinePatches.delete(i),!a||Object.keys(a).length===0)continue;await this.store.entity.flushAllPendingSettings();let l=this.store.state?.system_config_rev??0,c=await this.store.ws.runSystemCommand("update_group_baseline",{group_id:i,config:a,...l>0?{expected_config_rev:l}:{}},this.store.activeSubentryId||null);if(this.store.host.isConnected===!1)return;if(c){this.store.ingestPayload(c,!1);let u=this.pendingGroupBaselinePatches.get(i);u&&Object.keys(u).length>0&&this.store.patchState(d=>({...d,device_groups:(d.device_groups||[]).map(m=>m.id===i?{...m,device_config:{...m.device_config||{},...u}}:m)}))}this.pendingGroupBaselinePatches.has(i)||this.store.showSavedToast()}}catch(a){if(this.pendingGroupBaselinePatches.delete(i),b(a)||this.store.studioRevMismatch||(await this.store.refreshState(),this.store.host.isConnected===!1))return;P(a)?this.store.showToast(this.store.t("sync.conflict_reloaded"),!0):this.store.showToast(y(a,this.store.t("groups.update_baseline_failed")),!0)}finally{this.groupBaselineChains.delete(i)}})();return this.groupBaselineChains.set(i,n),n}async updateGroupScope(e,o){if(e)try{await this.store.entity.flushAllPendingSettings();let i=this.store.state?.system_config_rev??0,s=await this.store.ws.runSystemCommand("update_group_baseline",{group_id:e,...o,...i>0?{expected_config_rev:i}:{}},this.store.activeSubentryId||null);s&&this.store.ingestPayload(s,!1),this.store.showSavedToast()}catch(i){if(b(i)||this.store.studioRevMismatch)return;if(P(i)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(i,this.store.t("groups.update_scope_failed")),!0)}}async copyDeviceToGroupBaseline(e,o,i){if(!e||!o){this.store.showToast(this.store.t("groups.choose_copy_source"),!0);return}try{await this.store.entity.flushAllPendingSettings();let s=this.store.state?.system_config_rev??0,r={group_id:e,source_subentry_id:o,...s>0?{expected_config_rev:s}:{}};i&&i.length&&(r.copy_keys=i);let n=await this.store.ws.runSystemCommand("update_group_baseline",r,this.store.activeSubentryId||null);n&&this.store.ingestPayload(n,!1),this.store.showToast(this.store.t("groups.copied_to_baseline"))}catch(s){if(b(s)||this.store.studioRevMismatch)return;if(P(s)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(s,this.store.t("groups.copy_to_baseline_failed")),!0)}}resolvedBatchTargetId(){return this.batch.resolvedBatchTargetId()}setBatchTargetFilter(e){this.batch.setBatchTargetFilter(e)}matchingBatchDevices(){return this.batch.matchingBatchDevices()}filteredControlTargets(e){return this.batch.filteredControlTargets(e)}getEffectiveBatchValue(e){return this.batch.getEffectiveBatchValue(e)}getEffectiveBatchPillStates(e){return this.batch.getEffectiveBatchPillStates(e)}stageBatchSetting(e,o){this.batch.stageBatchSetting(e,o)}stageBatchColor(e,o){this.batch.stageBatchColor(e,o)}stageBatchPillToggle(e,o,i){this.batch.stageBatchPillToggle(e,o,i)}resetBatchDraft(){this.batch.resetBatchDraft()}previewBatchDetachmentCount(){return this.batch.previewBatchDetachmentCount()}requestApplyBatchDraft(){this.batch.requestApplyBatchDraft()}async applyBatchDraft(){await this.batch.applyBatchDraft()}async applyBatchCopyFromDevice(e,o){await this.batch.applyBatchCopyFromDevice(e,o)}selectBleSurveyDevice(e){cr(this.store,e)}selectBleCalibrateArea(e,o=!1){ur(this.store,e,o)}toggleBleLiveStream(e){pr(this.store,e)}getActiveSurveyDevice(){return fi(this.store)}async setBleScannerOffset(e,o){await mr(this.store,e,o)}async captureBleAreaSignature(e){await hr(this.store,e)}async clearBleAreaSignature(e){await vi(this.store,e)}requestClearBleAreaSignature(e,o){gr(this.store,e,o)}async setAreaFusion(e,o){await _r(this.store,e,o)}async setAreaIlluminance(e,o){await fr(this.store,e,o)}async setAreaClimate(e,o){await vr(this.store,e,o)}async calibrateAreaIlluminance(e){await yr(this.store,this,e)}};var Un=[2e3,5e3,15e3,6e4],Ao=class{store;subGen=0;stateReqSeq=0;lastAppliedReqSeq=0;applyingRefreshState=!1;wsUnsub=null;inFlightSubKey=null;subscribedKey="";reconnectTimer=null;reconnectAttempt=0;boundConnection=null;forceFullInitialOnNextSubscribe=!1;bleSurveyDeltaListeners=new Set;onConnectionReady=()=>{this.store.studioRevMismatch||!this.store.host.isConnected||(this.reconnectAttempt=0,this.forceFullInitialOnNextSubscribe=!0,this.clearReconnectTimer(),this.store.ensureSubscription(!0))};constructor(e){this.store=e}clearReconnectTimer(){this.reconnectTimer&&(clearTimeout(this.reconnectTimer),this.reconnectTimer=null)}syncConnectionListener(){let e=this.store.host.isConnected?this.store.ws.hass?.connection??null:null;this.boundConnection!==e&&(this.detachConnectionListener(),e&&typeof e.addEventListener=="function"&&(e.addEventListener("ready",this.onConnectionReady),this.boundConnection=e))}detachConnectionListener(){if(this.boundConnection&&typeof this.boundConnection.removeEventListener=="function")try{this.boundConnection.removeEventListener("ready",this.onConnectionReady)}catch{}this.boundConnection=null}teardownSubscription(){if(this.subGen+=1,this.inFlightSubKey=null,typeof this.wsUnsub=="function")try{this.wsUnsub()}catch{}this.wsUnsub=null,this.subscribedKey=""}subscribeBleSurveyDelta(e){return this.bleSurveyDeltaListeners.add(e),()=>{this.bleSurveyDeltaListeners.delete(e)}}desiredResources(){let e=["system"],o=String(this.store.activeSiteId||"primary").trim().toLowerCase();o&&e.push(`site/${o}`);let i=this.store.deviceSelected&&this.store.activeSubentryId||"";i&&e.push(`device/${i}`);let s=this.store.currentScope,r=this.store.currentViewId;return(s==="system"&&r==="area_tracking"||s==="device"&&r==="presence")&&e.push("presence"),(s==="system"&&(r==="photos"||r==="system_sync")||s==="device"&&r==="display"||this.store.photoPickerModal.open)&&e.push("photos"),(r==="discovered_devices"||r==="select_device_prompt"||r==="system_overview")&&e.push("discovered"),s==="system"&&r==="system_sync"&&e.push("groups"),this.store.shouldIncludeLogs()&&this.store.can("logs.read")&&e.push("logs"),e}desiredSubscriptionKey(){let e=this.desiredResources(),o=this.store.currentScope==="system"&&this.store.currentViewId==="area_tracking"&&this.store.bleLiveStreamActive&&this.store.bleSurveySubentryId||"";return`${e.join(",")}|${o}`}async ensureSubscription(e=!1){if(this.store.studioRevMismatch||!this.store.ws.hass?.connection)return;let o=this.store.desiredSubscriptionKey();if(!e&&(this.wsUnsub||this.inFlightSubKey===o)&&this.subscribedKey===o)return;this.clearReconnectTimer(),this.store.teardownSubscription();let i=++this.subGen;this.inFlightSubKey=o,this.subscribedKey=o;let s=this.desiredResources(),r=String(this.store.activeSiteId||"primary").trim().toLowerCase()||null,n=this.store.deviceSelected&&this.store.activeSubentryId||null,a=this.store.currentScope==="system"&&this.store.currentViewId==="area_tracking"&&this.store.bleLiveStreamActive&&this.store.bleSurveySubentryId||null,l=s.includes("logs"),c=!e&&!this.forceFullInitialOnNextSubscribe,u=!(c&&this.store.state?.catalog),d=!(c&&this.store.state?.locale_strings);try{let m=await this.store.ws.subscribe({resources:s,siteId:r,subentryId:n,surveySubentryId:a,includeCatalog:u,includeLocale:d},p=>{i!==this.subGen||!p||this.handleSubscriptionEvent(p,l)});if(i!==this.subGen){try{m()}catch{}return}this.inFlightSubKey=null,this.wsUnsub=m,this.subscribedKey=o,this.reconnectAttempt=0,this.forceFullInitialOnNextSubscribe=!1}catch(m){if(i!==this.subGen)return;if(this.inFlightSubKey=null,this.subscribedKey="",this.forceFullInitialOnNextSubscribe=!0,b(m)||this.store.studioRevMismatch){this.store.handleStudioRevMismatch();return}this.store.state?this.store.deviceLoading&&(this.store.deviceLoading=!1,this.store.loadError=y(m,this.store.t("shell.connect_failed")),this.store.host.requestUpdate()):(this.store.loading=!1,this.store.deviceLoading=!1,this.store.loadError=y(m,this.store.t("shell.connect_failed")),this.store.host.requestUpdate());let p=Un[Math.min(this.reconnectAttempt,Un.length-1)]??6e4;this.reconnectAttempt+=1,this.clearReconnectTimer(),this.reconnectTimer=setTimeout(()=>{this.reconnectTimer=null,this.store.host.isConnected&&!this.store.studioRevMismatch&&this.store.ensureSubscription(!0)},p)}}async refreshPartialSections(e,o){if(this.store.studioRevMismatch||!this.store.ws.hass||e.length===0)return;let i=this.store.deviceSelected&&this.store.activeSubentryId||null,s=e.includes("system_log")||e.includes("internal_logs");try{let r=await this.store.ws.getState({subentryId:i,siteId:this.store.activeSiteId||null,includeLogs:s,includeCatalog:!1,sections:e});if(this.store.host.isConnected===!1||this.store.studioRevMismatch)return;this.store.ingestPayload({...r,partial_sections:!0},s)}catch(r){if(b(r)||this.store.studioRevMismatch){this.store.handleStudioRevMismatch();return}o?.notifyError&&this.store.showToast(y(r,this.store.t("shell.load_failed")),!0)}}patchState(e){let o=this.store.state;if(!o)return;let i=e(o);i!==o&&(this.store.state=i,this.store.host.requestUpdate())}async refreshState(e){if(this.store.studioRevMismatch||!this.store.ws.hass)return;let o=++this.stateReqSeq,i=this.store.deviceSelected&&this.store.activeSubentryId||null,s=e?.includeLogs??this.store.shouldIncludeLogs();try{let r=await this.store.ws.getState({subentryId:i,siteId:this.store.activeSiteId||null,resources:this.desiredResources(),includeLogs:s});if(o<this.lastAppliedReqSeq)return;this.lastAppliedReqSeq=o,this.store.loadError="",this.store.loading=!1,this.applyingRefreshState=!0;try{this.store.ingestPayload(r,s)}finally{this.applyingRefreshState=!1}!this.wsUnsub&&!this.inFlightSubKey&&this.store.host.isConnected&&!this.store.studioRevMismatch&&this.store.ensureSubscription(!1)}catch(r){if(b(r)||this.store.studioRevMismatch){this.store.handleStudioRevMismatch();return}if(o<this.lastAppliedReqSeq)return;this.store.loading=!1,this.store.deviceLoading=!1,this.store.loadError=y(r,this.store.t("shell.load_failed")),this.store.host.requestUpdate()}}handleSubscriptionEvent(e,o){if(!e||typeof e!="object")return;let i=e;if(i.type==="ble_survey_delta"){this.store.applyBleSurveyDelta(i);return}this.lastAppliedReqSeq=++this.stateReqSeq;let s=e;this.store.loading=!1,this.store.loadError="",this.store.ingestPayload(s,o)}applyBleSurveyDelta(e){if(!this.store.state||!this.store.bleLiveStreamActive)return;let o=String(e.subentry_id||this.store.bleSurveySubentryId||this.store.state.subentry_id||""),i=this.store.state.system_devices,s=this.store.state.live,r=!1,n=!1;if(Array.isArray(e.ble_survey_rows)){let a=e.ble_survey_rows,l=a.find(c=>c.is_winner);if(Array.isArray(i)&&o){let c=!1;i=i.map(u=>{if(u.subentry_id!==o)return u;c=!0;let d=l&&typeof l.effective_rssi=="number"?Math.round(l.effective_rssi):u.ble_winning_rssi,m=l&&typeof l.distance_m=="number"?l.distance_m:u.ble_winning_distance_m;return{...u,ble_survey_rows:a,...d!==void 0?{ble_winning_rssi:d}:{},...m!==void 0?{ble_winning_distance_m:m}:{},ble_packets_seen:typeof e.ble_packets_seen=="number"?e.ble_packets_seen:u.ble_packets_seen,active_area_name:l?.area_name||u.active_area_name}}),r=c}this.store.state.subentry_id===o&&s&&typeof e.ble_closest_proxy=="string"&&(s={...s,ble_closest_proxy:e.ble_closest_proxy},n=!0)}if(!(!r&&!n)){if(this.store.state={...this.store.state,system_devices:i,live:s},this.bleSurveyDeltaListeners.size>0){for(let a of this.bleSurveyDeltaListeners)try{a(e)}catch{}return}this.store.host.requestUpdate()}}mergeFrozenBleRows(e){return this.store.currentScope!=="system"||this.store.currentViewId!=="area_tracking"||this.store.bleLiveStreamActive||!Array.isArray(e)?e:e.map(o=>{if(!o.subentry_id)return o;let i=this.store.bleSurveyFrozen.get(o.subentry_id);return i?{...o,ble_survey_rows:i.rows.map(s=>({...s})),ble_packets_seen:i.packetsSeen,active_area_name:i.activeAreaName}:(this.store.bleSurveyFrozen.set(o.subentry_id,{rows:(o.ble_survey_rows||[]).map(s=>({...s})),packetsSeen:o.ble_packets_seen??0,activeAreaName:o.active_area_name||""}),o)})}buildMergedSystemFields(e,o,i){let s=e.studio_rev??o?.studio_rev,r=e.session??o?.session,n=e.subscribed_resources??o?.subscribed_resources,a=e.system_info??o?.system_info,l=e.locale_strings??o?.locale_strings,c=e.has_security_pin??o?.has_security_pin,u=e.wallpaper_token??o?.wallpaper_token,d=e.photo_library_counts??o?.photo_library_counts,m=e.device_photo_previews!==void 0?e.device_photo_previews:o&&o.subentry_id===e.subentry_id?o.device_photo_previews:void 0,p=e.ble_area_signatures??o?.ble_area_signatures,h=e.catalog??o?.catalog;return{...s!==void 0?{studio_rev:s}:{},...r!==void 0?{session:r}:{},...n!==void 0?{subscribed_resources:n}:{},...a!==void 0?{system_info:a}:{},...l!==void 0?{locale_strings:l}:{},...c!==void 0?{has_security_pin:c}:{},...u!==void 0?{wallpaper_token:u}:{},system_devices:e.system_devices!==void 0?this.mergeFrozenBleRows(e.system_devices):o?.system_devices??[],discovered_latter_devices:e.discovered_latter_devices??o?.discovered_latter_devices??[],ignored_latter_devices:e.ignored_latter_devices??o?.ignored_latter_devices??[],discovered_ble_devices:e.discovered_ble_devices!==void 0?this.stabilizeDiscoveredBle(e.discovered_ble_devices,e.system_devices??o?.system_devices??[]):o?.discovered_ble_devices??[],system_controls:e.system_controls??o?.system_controls??[],photo_collections:e.photo_collections??o?.photo_collections??[],...d!==void 0?{photo_library_counts:d}:{},...m!==void 0?{device_photo_previews:m}:{},...p!==void 0?{ble_area_signatures:p}:{},...h!==void 0?{catalog:h}:{},internal_logs:i||Array.isArray(e.internal_logs)&&e.internal_logs.length>0?e.internal_logs||[]:this.store.shouldIncludeLogs()?o?.internal_logs||[]:[]}}applyPendingOverlays(e,o,i=!1){let s=this.store.entity.getEffectiveSystemPatch();if(Object.keys(s).length>0&&e.system_config&&(e.system_config={...e.system_config,...s}),po(this.store,e,o),co(e,this.store.entity.getAllEffectiveDevicePatches()),i&&e.subentry_id){let r=this.store.entity.getEffectiveDevicePatch(e.subentry_id);Object.keys(r).length>0&&e.config&&Ne(e,r),xt(e,this.store.pendingEntityStates)}}pruneSessionCollections(e,o){if(Array.isArray(o.system_devices)){let i=new Set,s=new Set,r=new Set,n=new Set,a=!1;for(let l of o.system_devices)if(l.subentry_id&&(i.add(l.subentry_id),l.kind!=="ble_tag"&&s.add(l.subentry_id)),l.device_slug&&r.add(l.device_slug),Array.isArray(l.ble_survey_rows)&&l.ble_survey_rows.length>0){a=!0;for(let c of l.ble_survey_rows){let u=String(c.scanner_source||"").trim();u&&n.add(u)}}this.store.pruneKnownDeviceConfigRevs(i),this.store.batchCopySourceSubentryId&&!s.has(this.store.batchCopySourceSubentryId)&&(this.store.batchCopySourceSubentryId=""),this.store.newGroupSourceSubentryId&&!s.has(this.store.newGroupSourceSubentryId)&&(this.store.newGroupSourceSubentryId=""),this.store.pinnedCopySourceSubentryId&&!s.has(this.store.pinnedCopySourceSubentryId)&&(this.store.pinnedCopySourceSubentryId=""),this.store.backupRestoreSubentryId&&!i.has(this.store.backupRestoreSubentryId)&&(this.store.backupRestoreSubentryId=""),this.store.backupExportScope.startsWith("device:")&&!i.has(this.store.backupExportScope.slice(7))&&(this.store.backupExportScope="system"),this.store.logFilter.startsWith("device:")&&!r.has(this.store.logFilter.slice(7))&&(this.store.logFilter="all"),this.store.announceTarget&&this.store.announceTarget!=="all"&&this.store.announceTarget!=="occupied_areas"&&!r.has(this.store.announceTarget)&&(this.store.announceTarget="all");for(let[l,c]of Array.from(this.store.groupCopySourceDrafts.entries()))c&&!s.has(c)&&this.store.groupCopySourceDrafts.delete(l);for(let l of Array.from(this.store.bleSurveyFrozen.keys()))i.has(l)||this.store.bleSurveyFrozen.delete(l);if(a&&this.store.openProxyTrims.size>0)for(let l of Array.from(this.store.openProxyTrims))n.has(l)||this.store.openProxyTrims.delete(l)}if(Array.isArray(e.photo_collections)){let i=new Set(e.photo_collections.map(r=>r.id).filter(Boolean)),s=r=>!r||r.startsWith("__");if(!s(this.store.photosFilterCollection)&&!i.has(this.store.photosFilterCollection)&&(this.store.photosFilterCollection=O,this.store.photosPage=1),this.store.photosBulkTargetCollectionId&&!i.has(this.store.photosBulkTargetCollectionId)&&(this.store.photosBulkTargetCollectionId=""),this.store.photoPickerModal.open){let r=this.store.photoPickerModal,n=!s(r.collectionId)&&!i.has(r.collectionId),a=!s(r.filterCollection)&&!i.has(r.filterCollection);(n||a)&&(this.store.photoPickerModal={...r,...n?{collectionId:O}:{},...a?{filterCollection:O,page:1}:{}})}this.store.photoUploadModal.open&&this.store.photoUploadModal.collectionId&&!i.has(this.store.photoUploadModal.collectionId)&&(this.store.photoUploadModal={...this.store.photoUploadModal,collectionId:""}),this.store.mediaImportModal.open&&this.store.mediaImportModal.collectionId&&!i.has(this.store.mediaImportModal.collectionId)&&(this.store.mediaImportModal={...this.store.mediaImportModal,collectionId:""}),this.store.photoEditModal.open&&this.store.photoEditModal.collections.some(r=>!i.has(r))&&(this.store.photoEditModal={...this.store.photoEditModal,collections:this.store.photoEditModal.collections.filter(r=>i.has(r))})}if(e.discovered_ble_devices!==void 0&&this.store.discoveredBlePersonDrafts.size>0){let i=new Set,s=[...o.discovered_ble_devices||[],...this.store.discoveredBleFrozenSnapshot||[]];for(let r of s){let n=String(r.target_address||"").trim().toLowerCase(),a=String(r.title||"").trim().toLowerCase();n&&i.add(n),a&&i.add(a)}for(let r of Array.from(this.store.discoveredBlePersonDrafts.keys()))i.has(r)||this.store.discoveredBlePersonDrafts.delete(r)}if(Array.isArray(e.discovered_latter_devices)&&(this.store.discoveredLatterGroupDrafts.size>0||this.store.discoveredLatterPersonDrafts.size>0)){let i=new Set(e.discovered_latter_devices.map(s=>s.esphome_device_id).filter(Boolean));for(let s of Array.from(this.store.discoveredLatterGroupDrafts.keys()))i.has(s)||this.store.discoveredLatterGroupDrafts.delete(s);for(let s of Array.from(this.store.discoveredLatterPersonDrafts.keys()))i.has(s)||this.store.discoveredLatterPersonDrafts.delete(s)}if(Array.isArray(e.device_groups)&&(this.store.openGroupIds.size>0||this.store.groupCopySourceDrafts.size>0)){let i=new Set(e.device_groups.map(s=>s.id).filter(Boolean));for(let s of Array.from(this.store.openGroupIds))i.has(s)||this.store.openGroupIds.delete(s);for(let s of Array.from(this.store.groupCopySourceDrafts.keys()))i.has(s)||this.store.groupCopySourceDrafts.delete(s)}if(Array.isArray(e.live?.area_presence_grid)&&this.store.openFusionAreas.size>0){let i=new Set(e.live.area_presence_grid.map(s=>s.area_id).filter(Boolean));for(let s of Array.from(this.store.openFusionAreas))i.has(s)||this.store.openFusionAreas.delete(s)}}ingestPayload(e,o){let i=this.store.state;if(e.partial_sections&&i){let d={...i};e.studio_rev!==void 0&&(d.studio_rev=e.studio_rev),e.discovered_ble_devices!==void 0&&(d.discovered_ble_devices=this.stabilizeDiscoveredBle(e.discovered_ble_devices,e.system_devices??i.system_devices)),e.discovered_latter_devices!==void 0&&(d.discovered_latter_devices=e.discovered_latter_devices),e.ignored_latter_devices!==void 0&&(d.ignored_latter_devices=e.ignored_latter_devices),e.internal_logs!==void 0&&(d.internal_logs=e.internal_logs),e.system_devices!==void 0&&(d.system_devices=this.mergeFrozenBleRows(e.system_devices)),e.photo_collections!==void 0&&(d.photo_collections=e.photo_collections),e.photo_library_counts!==void 0&&(d.photo_library_counts=e.photo_library_counts),e.wallpaper_token!==void 0&&(d.wallpaper_token=e.wallpaper_token),e.device_photo_previews!==void 0&&(d.device_photo_previews=e.device_photo_previews),e.system_controls!==void 0&&(d.system_controls=e.system_controls),e.ble_area_signatures!==void 0&&(d.ble_area_signatures=e.ble_area_signatures),e.issues!==void 0&&(d.issues=e.issues),e.device_groups!==void 0&&(d.device_groups=e.device_groups),e.system_config!==void 0&&(d.system_config=e.system_config),e.catalog!==void 0&&(d.catalog=e.catalog),e.locale_strings!==void 0&&(d.locale_strings=e.locale_strings);let m=this.buildMergedSystemFields(d,i,o);this.pruneSessionCollections(e,m),this.store.state=d,this.store.host.requestUpdate();return}this.applyingRefreshState||(this.lastAppliedReqSeq=++this.stateReqSeq);let s=i?.system_config,r=this.buildMergedSystemFields(e,i,o);if(Array.isArray(r.system_devices))for(let d of r.system_devices)d.subentry_id&&typeof d.device_config_rev=="number"&&d.device_config_rev>0&&this.store.recordKnownDeviceConfigRev(d.subentry_id,d.device_config_rev);if(e.subentry_id&&e.device_config_rev>0&&this.store.recordKnownDeviceConfigRev(e.subentry_id,e.device_config_rev),this.pruneSessionCollections(e,r),this.store.deviceSelected&&this.store.activeSubentryId&&Array.isArray(r.system_devices)&&!r.system_devices.some(d=>d.subentry_id===this.store.activeSubentryId)){let d={...e,...r,device_prefs:e.device_prefs||[]};this.applyPendingOverlays(d,s,!1),this.store.state=d,this.store.redirectInvalidDeviceRoute(this.store.activeSubentryId);return}if(this.store.deviceSelected&&this.store.activeSubentryId&&e.subentry_id!==this.store.activeSubentryId){let d=i&&i.subentry_id===this.store.activeSubentryId,m={...d?i:e,version:e.version??i?.version??"",system_config_rev:e.system_config_rev??i?.system_config_rev??0,issues:e.issues??i?.issues??[],ble_proxy_count:e.ble_proxy_count??i?.ble_proxy_count??0,device_groups:e.device_groups??i?.device_groups??[],system_config:e.system_config??i?.system_config,...r,subentry_id:d?i.subentry_id:"",title:d?i.title:"",device_config_rev:d?i.device_config_rev:0,capabilities:d?i.capabilities:{},config:d?i.config:{},device_prefs:d?i.device_prefs:[],quick_actions:d?i.quick_actions??[]:[],speaker_volume:d?i.speaker_volume??null:null,esphome:d?i.esphome:{device:{},sections:[]},device_photo_previews:d?i.device_photo_previews??null:null,...d&&i.links!==void 0?{links:i.links}:{},live:(()=>{let p=e.live?.area_presence_grid??(d?i.live.area_presence_grid:void 0);return d?{...i.live,...p!==void 0?{area_presence_grid:p}:{}}:{...p!==void 0?{area_presence_grid:p}:{}}})()};this.applyPendingOverlays(m,s,!1),this.store.deviceLoading=!d,this.store.state=m,this.store.ensureDefaultSurveyDevice(),this.store.ensureDefaultDoorbellTester(),this.store.ensureValidBatchTargetFilter(),this.store.syncLiveClockTimer(),this.store.host.requestUpdate(),!d&&this.store.host.isConnected&&this.store.ws.hass&&!this.store.studioRevMismatch?this.store.ensureSubscription(!1):this.reconcileDesiredSubscription();return}this.store.deviceLoading=!1;let n=!!(i&&i.subentry_id===e.subentry_id),a=e.live!==void 0?e.live.area_presence_grid!==void 0?e.live:{...e.live,...i?.live?.area_presence_grid!==void 0?{area_presence_grid:i.live.area_presence_grid}:{}}:i?.live??{},l={...n&&i?i:{},...e,title:e.title??(n?i?.title:void 0)??"",version:e.version??i?.version??"",system_config_rev:e.system_config_rev??i?.system_config_rev??0,device_config_rev:e.device_config_rev??(n?i?.device_config_rev:void 0)??0,issues:e.issues??i?.issues??[],ble_proxy_count:e.ble_proxy_count??i?.ble_proxy_count??0,device_groups:e.device_groups??i?.device_groups??[],system_config:e.system_config??i?.system_config,capabilities:e.capabilities??(n?i?.capabilities:void 0)??{},config:e.config??(n?i?.config:void 0)??{},esphome:e.esphome??(n?i?.esphome:void 0)??{device:{},sections:[]},quick_actions:e.quick_actions??(n?i?.quick_actions:void 0)??[],speaker_volume:e.speaker_volume!==void 0?e.speaker_volume:n?i?.speaker_volume??null:null,...e.links!==void 0?{links:e.links}:n&&i?.links!==void 0?{links:i.links}:{},...r,live:a,device_prefs:e.device_prefs??(n?i?.device_prefs:void 0)??[]};this.applyPendingOverlays(l,s,!0),this.store.currentScope==="device"&&this.store.deviceSelected&&l.subentry_id===this.store.activeSubentryId&&!We(this.store.currentViewId,l.capabilities,l.config?.kind)&&(this.store.currentViewId="dashboard",this.store.syncUrl(!0));let c=i?.wallpaper_token,u=l.wallpaper_token;this.store.state=l,this.store.ensureDefaultSurveyDevice(),this.store.ensureDefaultDoorbellTester(),this.store.ensureValidBatchTargetFilter(),this.store.syncLiveClockTimer(),this.store.host.requestUpdate(),this.reconcileDesiredSubscription(),u!==void 0&&u!==c&&(this.store.currentScope==="system"&&this.store.currentViewId==="photos"&&this.store.entity.loadPhotosPage(!0),this.store.photoPickerModal.open&&this.store.entity.loadPhotoPickerPage(!0))}reconcileDesiredSubscription(){this.store.host.isConnected&&this.store.ws.hass?.connection&&!this.store.studioRevMismatch&&(this.wsUnsub!==null||this.inFlightSubKey!==null)&&this.subscribedKey!==this.store.desiredSubscriptionKey()&&this.store.ensureSubscription(!1)}stabilizeDiscoveredBle(e,o){let s=Date.now(),r=new Set((o||[]).map(a=>String(a.device_slug||"").trim().toLowerCase()).filter(Boolean));for(let[a,l]of this.store.discoveredBleSeenCache.entries()){let c=String(l.candidate.slug||"").trim().toLowerCase();(s-l.lastSeenMs>9e4||c&&r.has(c))&&this.store.discoveredBleSeenCache.delete(a)}let n=[];for(let a of e){let l=String(a.target_address||"").trim().toLowerCase();l?this.store.discoveredBleSeenCache.set(l,{candidate:a,lastSeenMs:s}):n.push(a)}return[...Array.from(this.store.discoveredBleSeenCache.values(),a=>a.candidate),...n]}toggleDiscoveredBlePause(e){let o=e??!this.store.discoveredBlePaused;this.store.discoveredBlePaused=o,o?this.store.discoveredBleFrozenSnapshot=[...this.store.state?.discovered_ble_devices||[]]:this.store.discoveredBleFrozenSnapshot=null,this.store.syncDiscoveredBlePollTimer(),this.store.host.requestUpdate()}evictAdoptedBleCandidate(e){let o=String(e||"").trim().toLowerCase();o&&(this.store.discoveredBleSeenCache.delete(o),this.store.discoveredBlePersonDrafts.delete(o),this.store.discoveredBleFrozenSnapshot&&(this.store.discoveredBleFrozenSnapshot=this.store.discoveredBleFrozenSnapshot.filter(i=>String(i.target_address||"").trim().toLowerCase()!==o)))}ensureDefaultSurveyDevice(){let e=this.store.state?.system_devices;if(!Array.isArray(e)){this.store.bleSurveySubentryId||(this.store.bleSurveySubentryId=bt());return}let o=e.filter(r=>r.ble_tracked||r.kind==="ble_tag");if(this.store.bleSurveySubentryId&&o.some(r=>r.subentry_id===this.store.bleSurveySubentryId))return;let i=bt();if(i&&o.some(r=>r.subentry_id===i)){this.store.bleSurveySubentryId=i;return}let s=o.find(r=>r.subentry_id===this.store.activeSubentryId);this.store.bleSurveySubentryId=s?.subentry_id||o[0]?.subentry_id||""}ensureDefaultDoorbellTester(){let e=(this.store.state?.system_devices||[]).filter(o=>o.kind!=="ble_tag");this.store.doorbellTestSubentryId&&e.some(o=>o.subentry_id===this.store.doorbellTestSubentryId)||(this.store.doorbellTestSubentryId=e[0]?.subentry_id||"")}ensureValidBatchTargetFilter(){if(!this.store.batchTargetFilter.startsWith("group:"))return;let e=this.store.batchTargetFilter.slice(6);if(e==="custom")return;(this.store.state?.device_groups||[]).some(i=>i.id===e)||(this.store.batchTargetFilter="all",this.store.groups.resetBatchDraft())}};var To=class{store;constructor(e){this.store=e}openConfirm(e){this.store.modalError="",this.store.confirmModal={open:!0,kind:e.kind||"confirm",title:e.title,consequence:e.consequence,confirmLabel:e.confirmLabel,cancelLabel:e.cancelLabel||this.store.t("action.cancel"),danger:e.danger!==!1,blastRadiusCount:e.blastRadiusCount??null,blastRadiusLabel:e.blastRadiusLabel||"",busy:!1,onConfirm:e.onConfirm,onDownloadBackupFirst:e.onDownloadBackupFirst??null},this.store.host.requestUpdate()}closeConfirm(){this.store.confirmModal.busy||(this.store.modalError="",this.store.confirmModal=te(),this.store.host.requestUpdate())}async runConfirmedAction(){let e=this.store.confirmModal.onConfirm;if(!(!e||this.store.confirmModal.busy)){this.store.modalError="",this.store.confirmModal={...this.store.confirmModal,busy:!0},this.store.host.requestUpdate();try{await e(),this.store.modalError||(this.store.confirmModal=te())}catch(o){if(b(o)||this.store.studioRevMismatch){this.store.confirmModal=te();return}this.store.modalError||this.store.showToast(y(o,this.store.t("confirm.action_failed")),!0)}finally{this.store.confirmModal.busy&&(this.store.confirmModal={...this.store.confirmModal,busy:!1}),this.store.host.requestUpdate()}}}async saveSecurityPin(e){let o=e==="device"?"dev-security-pin-input":"sys-security-pin-input",i=(e==="device"?this.store.devicePinDraft:this.store.systemPinDraft).trim();if(!new RegExp(`^\\d{${C.pin_min_digits},${C.pin_max_digits}}$`).test(i)){let n=this.store.t("security.pin_format_error");this.store.setFieldError(o,n),this.store.showToast(n,!0);return}let r=e==="device"?this.store.activeSubentryId:"";if(!(e==="device"&&!r)){this.store.clearFieldError(o),this.store.pinBusy=!0,this.store.host.requestUpdate();try{r?await this.store.entity.flushDeviceBucket(r):await this.store.entity.flushSystemSettings();let n={pin:i};r&&(n.subentry_id=r);let a=await this.store.ws.runSystemCommand("set_security_pin",n,this.store.activeSubentryId||null);this.store.devicePinDraft="",this.store.systemPinDraft="",this.store.showDevicePin=!1,this.store.showSystemPin=!1,a&&this.store.ingestPayload(a,!1),this.store.showToast(this.store.t("security.pin_saved"))}catch(n){if(b(n)||this.store.studioRevMismatch)return;this.store.showToast(y(n,this.store.t("security.pin_save_failed")),!0)}finally{this.store.pinBusy=!1,this.store.host.requestUpdate()}}}async clearSecurityPin(e,o){let i=e==="device"?o??this.store.activeSubentryId:"";if(!(e==="device"&&!i)){this.store.pinBusy=!0,this.store.host.requestUpdate();try{i?await this.store.entity.flushDeviceBucket(i):await this.store.entity.flushSystemSettings();let s={clear:!0};i&&(s.subentry_id=i);let r=await this.store.ws.runSystemCommand("set_security_pin",s,this.store.activeSubentryId||null);this.store.devicePinDraft="",this.store.systemPinDraft="",this.store.showDevicePin=!1,this.store.showSystemPin=!1,r&&this.store.ingestPayload(r,!1),this.store.showToast(this.store.t("security.pin_cleared"))}catch(s){if(b(s)||this.store.studioRevMismatch)return;this.store.showToast(y(s,this.store.t("security.pin_clear_failed")),!0)}finally{this.store.pinBusy=!1,this.store.host.requestUpdate()}}}requestClearSecurityPin(e){let o=e==="device"?this.store.activeSubentryId:"";if(e==="device"&&!o)return;let i=e==="system"?(this.store.state?.system_devices||[]).filter(r=>r.kind!=="ble_tag").length:1,s=e==="device"&&this.store.hasSystemSecurityPin?"confirm.clear_device_pin.body":"confirm.clear_pin.body";this.openConfirm({kind:"clear_pin",title:this.store.t("confirm.clear_pin.title"),consequence:this.store.t(s),confirmLabel:this.store.t("confirm.clear_pin.confirm"),danger:!0,blastRadiusCount:i>0?i:null,onConfirm:async()=>{await this.clearSecurityPin(e,o)}})}async rotateSigningKey(){try{let e=await this.store.ws.runSystemCommand("rotate_signing_key",{},this.store.activeSubentryId||null);this.store.entity.clearCameraPreviewCache(),e&&this.store.ingestPayload(e,!1),this.store.showToast(this.store.t("security.signing_key_rotated"))}catch(e){if(b(e)||this.store.studioRevMismatch)return;this.store.showToast(y(e,this.store.t("security.signing_key_rotate_failed")),!0)}}requestRotateSigningKey(){let e=(this.store.state?.system_devices||[]).filter(o=>o.kind!=="ble_tag").length;this.openConfirm({kind:"rotate_signing_key",title:this.store.t("confirm.rotate_signing_key.title"),consequence:this.store.t("confirm.rotate_signing_key.body"),confirmLabel:this.store.t("confirm.rotate_signing_key.confirm"),danger:!0,blastRadiusCount:e>0?e:null,onConfirm:async()=>{await this.rotateSigningKey()}})}resolveConfigEntryId(){return this.store.state?.links?.entry_id||""}async triggerSignedPathDownload(e){let o=await this.store.ws.signHaPath(e,300),i=document.createElement("a");i.href=o,i.download="",document.body.appendChild(i),i.click(),document.body.removeChild(i)}async downloadDeviceDiagnostics(){let e=this.resolveConfigEntryId(),o=this.store.state?.links?.latter_device_id||"";if(!e){this.store.showToast(this.store.t("support.diagnostics_unavailable"),!0);return}let i=o?`/api/diagnostics/config_entry/${encodeURIComponent(e)}/device/${encodeURIComponent(o)}`:`/api/diagnostics/config_entry/${encodeURIComponent(e)}`;try{await this.triggerSignedPathDownload(i)}catch(s){if(b(s)||this.store.studioRevMismatch)return;this.store.showToast(y(s,this.store.t("support.diagnostics_failed")),!0)}}async downloadSystemDiagnostics(){let e=this.resolveConfigEntryId();if(!e){this.store.showToast(this.store.t("support.diagnostics_unavailable"),!0);return}let o=`/api/diagnostics/config_entry/${encodeURIComponent(e)}`;try{await this.triggerSignedPathDownload(o)}catch(i){if(b(i)||this.store.studioRevMismatch)return;this.store.showToast(y(i,this.store.t("support.system_diagnostics_failed")),!0)}}formatSystemInfoSummary(){let e=this.store.state?.system_info,o=e?.ha_version||this.store.hass?.config?.version||"\u2014",i=e?.integration_version||this.store.state?.version||"\u2014",s=e?.supported_protocol_rev?e.min_protocol_rev&&e.min_protocol_rev!==e.supported_protocol_rev?`v${e.min_protocol_rev}\u2013v${e.supported_protocol_rev}`:`v${e.supported_protocol_rev}`:"\u2014",r=String(e?.studio_rev??92),n=this.store.state?.system_devices||[],a=n.filter(c=>c.kind!=="ble_tag").length,l=n.filter(c=>c.kind==="ble_tag").length;return[`Home Assistant: ${o}`,`Latter integration: v${i}`,`Protocol v1: ${s}`,`Studio contract: rev ${r}`,`Managed Devices: ${n.length} (${a} displays, ${l} BLE trackers)`].join(`
`)}async copySystemInfoSummary(){let e=this.store.host.renderRoot||this.store.host.shadowRoot,o=await ci(this.formatSystemInfoSummary(),e);this.store.showToast(o?this.store.t("support.copied_summary"):this.store.t("support.copy_summary_failed"),!o)}openColorWheelModal(e){let o=e==="device"?this.store.activeSubentryId:"";if(e==="device"&&!o)return;this.store.modalError="",this.store.clearFieldError("latter-cw-hex");let i=e==="device"&&_e(this.store.state?.config?.device_custom_color)?String(this.store.state?.config?.device_custom_color).toUpperCase():Os(this.store.host);this.store.colorWheelModal={open:!0,targetScope:e,targetSubentryId:o,hex:i,name:"",busy:!1,painted:this.store.colorWheelModal.painted},this.store.host.requestUpdate()}closeColorWheelModal(){this.store.cancelTransientTimer("color_wheel_raf"),this.store.modalError="",this.store.clearFieldError("latter-cw-hex"),this.store.colorWheelModal={...this.store.colorWheelModal,open:!1,targetSubentryId:"",busy:!1},this.store.host.requestUpdate()}async saveColorWheelSelection(){if(this.store.colorWheelModal.busy)return;let{targetScope:e,targetSubentryId:o}=this.store.colorWheelModal;if(e==="device"&&!o)return;let i=this.store.colorWheelModal.hex.trim().toUpperCase();if(!_e(i)){let s=this.store.t("color_wheel.invalid_hex");this.store.setFieldError("latter-cw-hex",s),this.store.showToast(s,!0);return}this.store.clearFieldError("latter-cw-hex"),this.store.modalError="",this.store.colorWheelModal={...this.store.colorWheelModal,busy:!0},this.store.host.requestUpdate();try{let s=this.store.colorWheelModal.name.trim()||i,r=[...this.store.state?.system_config?.custom_colors||[]];if(!r.some(n=>n.hex.toUpperCase()===i)){if(r.length>=T.custom_colors_max){let n=this.store.t("lists.max_entries_reached",{cap:T.custom_colors_max});this.store.modalError=n,this.store.showToast(n,!0);return}r.push({name:s,hex:i}),this.store.entity.stageSystemSetting("custom_colors",r),await this.store.entity.flushSystemSettings({fromModal:!0})}!this.store.modalError&&e==="device"&&o&&this.store.activeSubentryId===o&&(this.store.entity.applyDeviceCustomColor(i,!0),await this.store.entity.flushDeviceBucket(o,{fromModal:!0})),this.store.modalError||this.closeColorWheelModal()}finally{this.store.colorWheelModal.busy&&(this.store.colorWheelModal={...this.store.colorWheelModal,busy:!1},this.store.host.requestUpdate())}}async removeDeviceById(e){let o=String(e||"").trim();if(o)try{this.store.entity.discardDeviceBucket(o);let i=await this.store.ws.runSystemCommand("remove_device",{subentry_id:o},this.store.activeSubentryId||null);this.store.activeSubentryId===o&&(this.store.onActiveDeviceChanged(o,"",{discardPrevPending:!0}),this.store.currentScope="device",this.store.currentViewId="select_device_prompt",this.store.syncUrl(!0)),i&&this.store.ingestPayload(i,!1),this.store.showToast(this.store.t("dev_system.removed_toast"))}catch(i){if(b(i)||this.store.studioRevMismatch)return;throw this.store.showToast(y(i,this.store.t("dev_system.remove_failed")),!0),i}}requestRemoveDevice(e,o){let i=String(e||"").trim();if(!i)return;let s=o||"Device",n=(this.store.state?.system_devices||[]).find(a=>a.subentry_id===i)?.kind==="ble_tag"||this.store.state?.subentry_id===i&&this.store.state?.config?.kind==="ble_tag";this.openConfirm({kind:"remove_device",title:this.store.t("confirm.remove_device.title",{title:s}),consequence:this.store.t(n?"confirm.remove_ble_tag.body":"confirm.remove_device.body",{title:s}),confirmLabel:this.store.t("confirm.remove_device.confirm"),danger:!0,blastRadiusCount:1,onDownloadBackupFirst:()=>{this.exportBackup(i)},onConfirm:async()=>{await this.removeDeviceById(i)}})}openResetDeviceModal(){if(!this.store.activeSubentryId)return;this.store.modalError="";let e=this.store.state?.config?.kind==="ble_tag";this.store.resetModal={open:!0,deviceSettings:!e,latterOptions:!0,busy:!1},this.store.host.requestUpdate()}closeResetDeviceModal(){this.store.modalError="",this.store.resetModal={...this.store.resetModal,open:!1,busy:!1},this.store.host.requestUpdate()}async confirmResetDevice(){if(this.store.resetModal.busy)return;let e=this.store.activeSubentryId;if(e&&!(!this.store.resetModal.deviceSettings&&!this.store.resetModal.latterOptions)){this.store.resetModal={...this.store.resetModal,busy:!0},this.store.host.requestUpdate();try{this.store.entity.discardDeviceBucket(e);let o=await this.store.ws.resetDevice({subentryId:e,deviceSettings:this.store.resetModal.deviceSettings,latterOptions:this.store.resetModal.latterOptions});this.closeResetDeviceModal(),o&&this.store.activeSubentryId===e&&this.store.ingestPayload(o,!1),this.store.showToast(this.store.t("dev_system.reset_toast"))}catch(o){if(this.store.resetModal={...this.store.resetModal,busy:!1},this.store.host.requestUpdate(),b(o)||this.store.studioRevMismatch)return;this.store.showToast(y(o,this.store.t("dev_system.reset_failed")),!0)}}}openAddBleModal(e){this.store.modalError="",this.store.addBleModal={open:!0,candidateAddr:e?.address||"",name:e?.name||"",address:e?.address||"",assignedPerson:"",bleCategory:"auto",busy:!1},this.store.host.requestUpdate()}closeAddBleModal(){this.store.modalError="",this.store.addBleModal={...this.store.addBleModal,open:!1,busy:!1},this.store.host.requestUpdate()}selectBleCandidateInModal(e){let o=(this.store.state?.discovered_ble_devices||[]).find(r=>r.target_address===e),i=o&&o.target_address||e,s=o&&o.title||"";this.store.addBleModal={...this.store.addBleModal,candidateAddr:e,address:o?i:this.store.addBleModal.address,name:s||this.store.addBleModal.name},this.store.host.requestUpdate()}async adoptLatterDevice(e,o,i="auto",s=""){e&&await this.store.runGuardedCommand(`adopt_latter:${e}`,async()=>{try{let r=await this.store.ws.runSystemCommand("add_latter_device",{esphome_device_id:e,device_group:i||"auto",assigned_person:s},this.store.activeSubentryId||null);this.store.discoveredLatterGroupDrafts.delete(e),this.store.discoveredLatterPersonDrafts.delete(e),r&&(this.store.ingestPayload(r,!1),r.adopted_subentry_id&&await this.store.switchSystemDevice(r.adopted_subentry_id,"dashboard")),this.store.showToast(this.store.t("discovered.adopted_toast",{title:o||"Device"}))}catch(r){if(b(r)||this.store.studioRevMismatch)return;this.store.showToast(y(r,this.store.t("discovered.adopt_failed")),!0)}})}async ignoreDiscoveredDevice(e,o){let i=String(e||"").trim();i&&await this.store.runGuardedCommand(`ignore_latter:${i}`,async()=>{try{await this.store.entity.flushSystemSettings();let s=this.store.state?.system_config_rev??0,r=await this.store.ws.runSystemCommand("ignore_discovered_device",{esphome_device_id:i,...s>0?{expected_config_rev:s}:{}},this.store.activeSubentryId||null);r&&this.store.ingestPayload(r,!1),this.store.showToast(this.store.t("discovered.ignored_toast",{title:o||i}))}catch(s){if(b(s)||this.store.studioRevMismatch)return;if(P(s)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(s,this.store.t("discovered.ignore_failed")),!0)}})}async unignoreDiscoveredDevice(e,o){let i=String(e||"").trim();i&&await this.store.runGuardedCommand(`unignore_latter:${i}`,async()=>{try{await this.store.entity.flushSystemSettings();let s=this.store.state?.system_config_rev??0,r=await this.store.ws.runSystemCommand("unignore_discovered_device",{esphome_device_id:i,...s>0?{expected_config_rev:s}:{}},this.store.activeSubentryId||null);r&&this.store.ingestPayload(r,!1),this.store.showToast(this.store.t("discovered.restored_toast",{title:o||i}))}catch(s){if(b(s)||this.store.studioRevMismatch)return;if(P(s)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(s,this.store.t("discovered.restore_failed")),!0)}})}async quickAdoptBleCandidate(e,o,i="",s="auto"){if(!e||!o)return;let r=o.trim().toLowerCase();await this.store.runGuardedCommand(`adopt_ble:${r}`,async()=>{try{let n=await this.store.ws.runSystemCommand("add_ble_device",{name:e,target_address:o,assigned_person:i,ble_category:s||"auto"},this.store.activeSubentryId||null);this.store.evictAdoptedBleCandidate(o),n&&(this.store.ingestPayload(n,!1),n.adopted_subentry_id&&await this.store.switchSystemDevice(n.adopted_subentry_id,"dashboard")),this.store.showToast(this.store.t("discovered.adopted_toast",{title:e}))}catch(n){if(b(n)||this.store.studioRevMismatch)return;this.store.showToast(y(n,this.store.t("discovered.add_ble_failed")),!0)}})}async confirmAddBleModal(){if(this.store.addBleModal.busy)return;let e=this.store.addBleModal.name.trim(),o=this.store.addBleModal.address.trim();if(!e||!o){this.store.showToast(this.store.t("discovered.add_ble_missing_fields"),!0);return}this.store.addBleModal={...this.store.addBleModal,busy:!0},this.store.host.requestUpdate();try{let i=await this.store.ws.runSystemCommand("add_ble_device",{name:e,target_address:o,assigned_person:this.store.addBleModal.assignedPerson,ble_category:this.store.addBleModal.bleCategory||"auto"},this.store.activeSubentryId||null);this.store.evictAdoptedBleCandidate(o),this.closeAddBleModal(),i&&(this.store.ingestPayload(i,!1),i.adopted_subentry_id&&await this.store.switchSystemDevice(i.adopted_subentry_id,"dashboard")),this.store.showToast(this.store.t("discovered.adopted_toast",{title:e}))}catch(i){if(this.store.addBleModal={...this.store.addBleModal,busy:!1},this.store.host.requestUpdate(),b(i)||this.store.studioRevMismatch)return;this.store.showToast(y(i,this.store.t("discovered.add_ble_failed")),!0)}}async checkSystemUpdates(){await this.store.runGuardedCommand("check_system_updates",async()=>{this.store.showToast(this.store.t("tools.checking_updates"));try{let e=await this.store.ws.runSystemCommand("check_system_updates",{},this.store.activeSubentryId||null);if(e){this.store.ingestPayload(e,!1);let o=e.update_check;if(o){if(o.available>0){let i=o.checked===1?this.store.t("tools.checked_devices_one"):this.store.t("tools.checked_devices_many",{count:o.checked});this.store.showToast(o.available===1?this.store.t("tools.updates_available_one_toast",{checkedDevices:i}):this.store.t("tools.updates_available_many_toast",{available:o.available,checkedDevices:i}))}else this.store.showToast(o.checked===1?this.store.t("tools.updates_up_to_date_one_toast"):this.store.t("tools.updates_up_to_date_many_toast",{checked:o.checked}));return}}this.store.showToast(this.store.t("tools.updates_finished"))}catch(e){if(b(e)||this.store.studioRevMismatch)return;this.store.showToast(y(e,this.store.t("tools.updates_failed")),!0)}})}async sendAnnouncement(){let e=this.store.announceMessage.trim();if(!e){let i=this.store.t("tools.enter_message_error");this.store.setFieldError("ann-message",i),this.store.showToast(i,!0);return}this.store.clearFieldError("ann-message");let o={mode:this.store.announceMode,target_device:this.store.announceTarget||"all",message:e};if(this.store.announceMode==="notify"){let i=this.store.announceTitle.trim();if(!i){let s=this.store.t("tools.enter_title_error");this.store.setFieldError("ann-title",s),this.store.showToast(s,!0);return}this.store.clearFieldError("ann-title"),o.title=i,o.priority=this.store.announcePriority,o.include_camera=this.store.announceIncludeCamera}await this.store.runGuardedCommand("send_announcement",async()=>{try{let i=await this.store.ws.runSystemCommand("send_announcement",o,this.store.activeSubentryId||null);i&&this.store.ingestPayload(i,!1),this.store.showToast(this.store.announceMode==="notify"?this.store.t("tools.notification_sent"):this.store.t("tools.broadcast_sent"))}catch(i){if(b(i)||this.store.studioRevMismatch)return;this.store.showToast(y(i,this.store.t("tools.announcement_failed")),!0)}})}async exportBackup(e,o){try{let i=new Date().toISOString().slice(0,10);if(o==="system"){let{bundle:n}=await this.store.ws.exportBackup("system");ft(`latter-system-backup-${i}.json`,n),this.store.showToast(this.store.t("tools.downloaded_system_backup"));return}if(e){let{bundle:n}=await this.store.ws.exportBackup("device",e),a=String(n.target_device||this.store.state?.config?.device_slug||"esphome");ft(`latter-device-${a}-backup-${i}.json`,n),this.store.showToast(this.store.t("tools.downloaded_device_backup"));return}let s=this.store.backupExportScope||"system",r=s.startsWith("device:")?s.slice(7):s!=="system"?s:"";if(r){let{bundle:n}=await this.store.ws.exportBackup("device",r),a=String(n.target_device||r);ft(`latter-device-${a}-backup-${i}.json`,n),this.store.showToast(this.store.t("tools.downloaded_device_backup"))}else{let{bundle:n}=await this.store.ws.exportBackup("system");ft(`latter-system-backup-${i}.json`,n),this.store.showToast(this.store.t("tools.downloaded_system_backup"))}}catch(i){if(b(i)||this.store.studioRevMismatch)return;this.store.showToast(y(i,this.store.t("tools.backup_export_failed")),!0)}}async parseBackupBundleFile(){if(!this.store.selectedBackupFile)return this.store.showToast(this.store.t("tools.choose_backup_file"),!0),null;let e=await this.store.selectedBackupFile.text(),o;try{o=JSON.parse(e)}catch{throw new Error(this.store.t("tools.backup_invalid_json"))}if(!o||typeof o!="object"||Array.isArray(o))throw new Error(this.store.t("tools.backup_invalid_json"));let i=o,s=String(i.scope||"");if(s!=="system"&&s!=="device")throw new Error(this.store.t("tools.backup_invalid_scope"));let r=s,n=r==="device"&&this.store.backupRestoreSubentryId||"";return r==="device"&&!n?(this.store.showToast(this.store.t("tools.choose_restore_device"),!0),null):{bundle:i,scope:r,targetId:n}}async restoreFromUploadedFile(){try{let e=await this.parseBackupBundleFile();if(!e)return;let{bundle:o,scope:i,targetId:s}=e,r=i==="system"?this.store.state?.system_config_rev??0:0,n=await this.store.ws.importBackup({scope:i,bundle:o,targetSubentryId:s||null,selectedSubentryId:this.store.activeSubentryId||null,...r>0?{expectedConfigRev:r}:{}});this.store.selectedBackupFile=null,this.store.mergeDomRevert({"input-restore-backup":""}),n&&this.store.ingestPayload(n,!1),this.store.showToast(i==="device"?this.store.t("tools.restored_device_backup"):this.store.t("tools.restored_system_backup"))}catch(e){if(b(e)||this.store.studioRevMismatch)return;if(P(e)){await this.store.refreshState(),this.store.showToast(this.store.t("sync.conflict_reloaded"),!0);return}this.store.showToast(y(e,this.store.t("tools.backup_restore_failed")),!0)}}async requestRestoreFromUploadedFile(){try{let e=await this.parseBackupBundleFile();if(!e)return;let{scope:o,targetId:i}=e,s=o==="device"?1:Math.max(1,(this.store.state?.system_devices||[]).length);this.openConfirm({kind:"restore_backup",title:this.store.t("confirm.restore_backup.title"),consequence:this.store.t("confirm.restore_backup.body"),confirmLabel:this.store.t("confirm.restore_backup.confirm"),danger:!0,blastRadiusCount:s,onDownloadBackupFirst:()=>{this.exportBackup(o==="device"?i:void 0,o)},onConfirm:async()=>{await this.restoreFromUploadedFile()}})}catch(e){this.store.showToast(y(e,this.store.t("tools.backup_restore_failed")),!0)}}onToggleLogsDetails(e){this.store.logsOpen!==e&&(this.store.logsOpen=e,this.store.host.requestUpdate(),this.store.ensureSubscription(!1))}formatVisibleLogs(){let e=this.store.state?.internal_logs||[],o=this.store.logFilter||"all",i=e.filter(s=>{let r=String(s.level||"").toUpperCase(),n=String(s.source||"").toLowerCase();if(o==="latter")return n==="studio"||n==="system"||n.includes("latter");if(o==="errors")return r==="WARNING"||r==="WARN"||r==="ERROR"||r==="CRITICAL";if(o.startsWith("device:")){let a=o.slice(7).toLowerCase();return n===a||String(s.message||"").toLowerCase().includes(a)}return!0});return i.length?i.map(s=>{let r=s.ts??"",n=r!==""?Rs(r,this.store.hass):"",a=String(s.level||"INFO").toUpperCase(),l=String(s.source||"latter");return`${n?`[${n}] `:""}${a} (${l}): ${String(s.message||"")}`}).join(`
`):this.store.t("tools.logs_empty")}async copyLogsToClipboard(){let e=this.store.host.renderRoot||this.store.host.shadowRoot,o=await ci(this.formatVisibleLogs(),e);this.store.showToast(o?this.store.t("tools.logs_copied"):this.store.t("tools.logs_copy_failed"),!o)}async clearInternalLogs(){try{let e=await this.store.ws.runSystemCommand("clear_internal_logs",{},this.store.activeSubentryId||null);e&&this.store.ingestPayload(e,!0),this.store.showToast(this.store.t("tools.logs_cleared"))}catch(e){if(b(e)||this.store.studioRevMismatch)return;this.store.showToast(y(e,this.store.t("tools.logs_clear_failed")),!0)}}};var Bi=3500,vl=2500,zn=class{host;ws;entity;groups;tools;sub;routingRt={routeApplying:!1,scrollGen:0,handoffArming:!1};currentScope="device";currentViewId="select_device_prompt";activeSubentryId="";activeSiteId="primary";deviceSelected=!1;deviceLoading=!1;state=null;loading=!0;loadError="";studioRevMismatch=!1;toastMessage="";toastIsError=!1;toastBypassModal=!1;toastSeq=0;modalError="";politeAnnouncement="";assertiveAnnouncement="";pendingCommands=new Set;fieldErrors={};otherAreasPresenceOpen=!1;pinnedSelectedIndex=null;pinnedExtraPagesBeforeShortcutModal=null;mediaImportProgress=null;politeSeq=0;assertiveSeq=0;toastTimer=null;toastDurationMs=Bi;toastPaused=!1;toastPendingAutoDismiss=!1;transientTimers=new Map;updateSubscribers=new Set;liveClockNowMs=Date.now();liveClockTimer=null;selectedBackupFile=null;deviceSortField="title";deviceSortAsc=!0;deviceCategoryFilter="all";discoveredBleSearch="";discoveredBleKindFilter="all";discoveredBleSort="name";discoveredBlePaused=!1;discoveredBleFrozenSnapshot=null;discoveredIgnoredOpen=!1;discoveredBlePersonDrafts=new Map;discoveredLatterGroupDrafts=new Map;discoveredLatterPersonDrafts=new Map;discoveredBleSeenCache=new Map;devicePinDraft="";systemPinDraft="";showDevicePin=!1;showSystemPin=!1;pinBusy=!1;worldClockNewLabel="";worldClockNewZone="";worldClockRowKeys=[];worldClockRowSeq=0;overviewAlarmsOpen=!1;activeCameraPreviewEntity="";cameraPreviewUrl="";photosFilterCollection=O;photosSearch="";photosPage=1;photosPageData=null;photosPageLoading=!1;photosPageError="";photosPageQueryKey="";photoKnownMetaCache=new Map;photosSelectMode=!1;photosSelectedIds=new Set;photosNewCollectionOpen=!1;photosNewCollectionName="";photosRenamingCollectionId="";photosRenamingCollectionName="";photosBulkTargetCollectionId="";newGroupFormOpen=!1;newGroupName="";newGroupDesc="";newGroupSourceSubentryId="";newGroupIncludeDisplay=!1;newGroupIncludeInterface=!1;openGroupIds=new Set;groupCopySourceDrafts=new Map;batchTargetFilter="all";batchCategoryFilter="all";batchCopySourceSubentryId="";openBatchCategories=new Set;batchDraft=new Map;bleSurveySubentryId=bt();bleCalibrateAreaId="";bleCalibrateHandoffActive=!1;bleLiveStreamActive=!0;bleSurveyFrozen=new Map;openProxyTrims=new Set;advancedBleOpen=!1;openFusionAreas=new Set;announceMode="notify";announceTarget="all";announceTitle="";announceMessage="";announcePriority="normal";announceIncludeCamera=!1;doorbellTestSubentryId="";doorbellTestReply="";backupExportScope="system";backupRestoreSubentryId="";logsOpen=!1;logFilter="all";selectedPinnedAreaId="";pendingPinnedAreaEntityId="";confirmModal=te();resetModal={open:!1,deviceSettings:!0,latterOptions:!0,busy:!1};addBleModal={open:!1,candidateAddr:"",name:"",address:"",assignedPerson:"",bleCategory:"auto",busy:!1};colorWheelModal={open:!1,targetScope:"system",targetSubentryId:"",hex:"",name:"",busy:!1,painted:!1};saveGroupModal={open:!1,subentryId:"",name:"",description:"",includeDisplay:!1,includeInterface:!1,busy:!1};shortcutModal={open:!1,listKey:"pinned_items",editIndex:null,kind:"route",routeTarget:"weather:moon",pageTarget:0,entityDomainFilter:"all",entityTarget:"",action:"",label:"",icon:"",iconSearch:"",iconStyleFilter:"all",badgeStyle:"",accent:"",confirm:!1,tilePage:0,tileCol:null,tileRow:null,tileColSpan:1,tileRowSpan:1};appConfigModal={open:!1,app:null};pinnedActivePage=0;pinnedExtraPages=0;pinnedCopySourceSubentryId="";cameraConfigModal={open:!1,cameraId:"",label:"",showListen:!1,showTalk:!1,showReply:!1,unlockEntity:""};photoUploadModal=Le();photoEditModal=de();mediaImportModal=ce();photoPickerModal=G();returnToPinnedModal=!1;pendingScrollCardId="";handoffTargetIds=new Set;pendingDomRevert=null;pendingSystemPatch={};pendingSystemPrevious={};systemSaveTimer=null;pendingBlankListSlots={calendar_entities:0,camera_entities:0,remotes_list:0,alarm_entities:0,thermostat_entities:0,lock_entities:0,garage_entities:0,vacuum_entities:0,broadcast_speakers:0,broadcast_phrases:0,doorbell_reply_phrases:0};pendingDeviceBuckets=new Map;pendingEntityStates=new Map;deviceConfigRevs=new Map;constructor(e){this.host=e,this.ws=new ro(()=>{this.handleStudioRevMismatch()},()=>this.localeOverlay),this.entity=new ko(this),this.groups=new Co(this),this.tools=new To(this),this.sub=new Ao(this)}get localeOverlay(){let e=this.state?.locale_strings;return e&&typeof e=="object"?e:null}get session(){return this.state?.session??null}get scopeContext(){let e=String(this.activeSiteId||this.state?.session?.active_site_id||"primary").trim().toLowerCase()||"primary";return this.currentScope==="device"&&this.deviceSelected&&this.activeSubentryId?{scope:"device",site_id:e,subentry_id:this.activeSubentryId}:{scope:e!=="primary"?"site":"system",site_id:e}}can(e){let o=this.state?.session;return o?Array.isArray(o.permissions)&&o.permissions.includes(e):!0}setSiteScope(e){let o=String(e||"primary").trim().toLowerCase()||"primary";o!==this.activeSiteId&&(this.activeSiteId=o,this.currentScope==="device"&&this.deviceSelected&&(this.deviceSelected=!1,this.activeSubentryId="",this.currentViewId="select_device_prompt"),this.host.requestUpdate(),this.host.isConnected&&!this.studioRevMismatch&&this.ensureSubscription(!0))}subscribeBleSurveyDelta(e){return this.sub.subscribeBleSurveyDelta(e)}t(e,o){return R(e,o,this.localeOverlay)}tPrefLabel(e,o){return ys(e,o,this.localeOverlay)}tPrefOption(e,o){return bs(e,o,this.localeOverlay)}openConfirm(e){this.tools.openConfirm(e)}closeConfirm(){this.tools.closeConfirm()}async runConfirmedAction(){await this.tools.runConfirmedAction()}getKnownDeviceConfigRev(e){let o=this.deviceConfigRevs.get(e)??0;return this.state?.subentry_id===e&&this.state.device_config_rev>0?Math.max(o,this.state.device_config_rev):o}recordKnownDeviceConfigRev(e,o){e&&o>0&&this.deviceConfigRevs.set(e,o)}pruneKnownDeviceConfigRevs(e){if(this.deviceConfigRevs.size!==0)for(let o of Array.from(this.deviceConfigRevs.keys()))e.has(o)||this.deviceConfigRevs.delete(o)}subscribe(e){return this.updateSubscribers.add(e),()=>{this.updateSubscribers.delete(e)}}notifySubscribers(){for(let e of this.updateSubscribers)try{e()}catch{}}syncDiscoveredBlePollTimer(){Vs(this)}activeTimerRemainingSec(){let e=this.state?.live;if(!e)return 0;if(e.timer_running&&e.timer_ends_at){let o=Date.parse(e.timer_ends_at);if(Number.isFinite(o))return Math.max(0,Math.ceil((o-this.liveClockNowMs)/1e3))}return Math.max(0,Math.round(Number(e.timer_remaining_sec||0)))}activeStopwatchElapsedSec(){let e=this.state?.live;if(!e)return 0;if(e.stopwatch_running&&e.stopwatch_started_at){let o=Date.parse(e.stopwatch_started_at);if(Number.isFinite(o))return Math.max(0,Math.floor((this.liveClockNowMs-o)/1e3))}return Math.max(0,Math.round(Number(e.stopwatch_elapsed_sec||0)))}hasActiveLiveCountdown(e){let o=this.state?.live;if(!o?.timer_running||!o.timer_ends_at)return!1;let i=Date.parse(o.timer_ends_at);return Number.isFinite(i)&&i>e}hasActiveLiveStopwatch(){let e=this.state?.live;return!!(e?.stopwatch_running&&e.stopwatch_started_at)}syncLiveClockTimer(){let e=Date.now();this.host.isConnected&&this.currentScope==="device"&&this.deviceSelected&&!this.deviceLoading&&this.currentViewId==="dashboard"&&(this.hasActiveLiveCountdown(e)||this.hasActiveLiveStopwatch())?(this.liveClockNowMs=e,this.liveClockTimer===null&&(this.liveClockTimer=setInterval(()=>{this.liveClockNowMs=Date.now(),this.host.requestUpdate(),!this.hasActiveLiveCountdown(this.liveClockNowMs)&&!this.hasActiveLiveStopwatch()&&this.liveClockTimer!==null&&(clearInterval(this.liveClockTimer),this.liveClockTimer=null)},1e3))):this.liveClockTimer!==null&&(clearInterval(this.liveClockTimer),this.liveClockTimer=null)}hostConnected(){this.sub.syncConnectionListener(),this.syncLiveClockTimer(),this.syncDiscoveredBlePollTimer(),this.ws.hass&&!this.studioRevMismatch&&this.ensureSubscription(!1)}hostDisconnected(){this.toastTimer&&(clearTimeout(this.toastTimer),this.toastTimer=null),this.toastPaused=!1,this.toastPendingAutoDismiss=!1,this.toastBypassModal=!1,this.modalError="",this.clearTransientTimers(),this.sub.clearReconnectTimer(),this.liveClockTimer!==null&&(clearInterval(this.liveClockTimer),this.liveClockTimer=null),this.entity.clearCameraPreviewCache(),this.bleSurveyFrozen.clear(),this.discoveredBleSeenCache.clear(),this.discoveredBleFrozenSnapshot=null,this.discoveredBlePersonDrafts.clear(),this.discoveredLatterGroupDrafts.clear(),this.discoveredLatterPersonDrafts.clear(),this.groupCopySourceDrafts.clear(),this.groups.resetBatchDraft(),this.fieldErrors={},this.otherAreasPresenceOpen=!1,this.pinnedSelectedIndex=null,this.pinnedExtraPagesBeforeShortcutModal=null,this.mediaImportProgress=null,this.pendingCommands.clear(),sn(),(this.photoUploadModal.files.length>0||this.photoUploadModal.open)&&(tn(this.photoUploadModal.files),this.photoUploadModal=Le()),this.confirmModal=te(),this.resetModal={...this.resetModal,open:!1,busy:!1},this.addBleModal={...this.addBleModal,open:!1,busy:!1},this.colorWheelModal={...this.colorWheelModal,open:!1,targetSubentryId:"",busy:!1,painted:!1},this.saveGroupModal={...this.saveGroupModal,open:!1,busy:!1},this.appConfigModal={open:!1,app:null},this.cameraConfigModal={...this.cameraConfigModal,open:!1},this.shortcutModal={...this.shortcutModal,open:!1},this.photoEditModal=de(),this.mediaImportModal=ce(),this.photoPickerModal=G(),this.photosPageData=null,this.photosPageLoading=!1,this.photosPageError="",this.photosPageQueryKey="",this.photoKnownMetaCache.clear(),this.returnToPinnedModal=!1,rn(),this.sub.detachConnectionListener(),this.entity.clearPendingEntityStates(),this.entity.flushAllPendingSettings(),this.teardownSubscription()}registerTransientTimer(e,o){let i=this.transientTimers.get(e);i&&i!==o&&(this.transientTimers.delete(e),i()),this.transientTimers.set(e,o)}cancelTransientTimer(e){let o=this.transientTimers.get(e);o&&(this.transientTimers.delete(e),o())}clearTransientTimers(){if(this.transientTimers.size===0)return;let e=[...this.transientTimers.values()];this.transientTimers.clear();for(let o of e)o()}hostUpdated(){Ws(this,this.routingRt)}mergeDomRevert(e){this.pendingDomRevert={controlIds:{...this.pendingDomRevert?.controlIds||{},...e}}}isHandoffTarget(e){return!!e&&this.handoffTargetIds.has(e)}clearHandoffTargets(){this.bleCalibrateHandoffActive=!1,this.handoffTargetIds.clear(),this.routingRt.handoffArming=!1}applySectionHandoff(e="",o){js(this,this.routingRt,e,o)}onMainFocusIn(e){Ys(this,this.routingRt,e)}handleStudioRevMismatch(){this.studioRevMismatch=!0,this.loading=!1,this.deviceLoading=!1,this.cancelTransientTimer("discovered_ble_poll"),this.sub.clearReconnectTimer(),this.teardownSubscription(),this.host.requestUpdate()}setHass(e){let o=this.ws.hass?.connection??null;this.ws.setHass(e),this.sub.syncConnectionListener(),e?.connection&&e.connection!==o&&this.host.isConnected&&!this.studioRevMismatch&&this.ensureSubscription(!1)}get hass(){return this.ws.hass}reloadPage(){globalThis.location.reload()}recordPoliteAnnouncementSilent(e){let o=String(e||"").trim();if(!o)return"";this.politeSeq+=1;let i=this.politeSeq%2===0?`${o}\u200B`:o;return this.politeAnnouncement=i,i}announcePolite(e){this.recordPoliteAnnouncementSilent(e)&&this.host.requestUpdate()}announceAssertive(e){let o=String(e||"").trim();o&&(this.assertiveSeq+=1,this.assertiveAnnouncement=this.assertiveSeq%2===0?`${o}\u200B`:o,this.host.requestUpdate())}showToast(e,o=!1,i=Bi,s){if(this.host.isConnected===!1)return;let r=String(e||""),n=!!o,a=s?.targetModal??!0;if(n&&this.hasOpenModal&&a){this.announceAssertive(r),this.modalError=r,this.host.requestUpdate();return}a&&(this.modalError=""),this.toastSeq+=1,this.toastMessage=r,this.toastIsError=n,this.toastBypassModal=n&&!a,this.toastDurationMs=Math.max(500,Number(i)||Bi),this.toastTimer&&(clearTimeout(this.toastTimer),this.toastTimer=null),n?(this.toastPendingAutoDismiss=!1,this.announceAssertive(r)):(this.announcePolite(r),this.toastPendingAutoDismiss=!0,this.toastPaused||(this.toastTimer=setTimeout(()=>{this.toastTimer=null,this.toastPendingAutoDismiss=!1,this.toastMessage="",this.host.requestUpdate()},this.toastDurationMs))),this.host.requestUpdate()}isCommandPending(e){return!!e&&this.pendingCommands.has(e)}async runGuardedCommand(e,o){if(!(!e||this.pendingCommands.has(e))){this.pendingCommands.add(e),this.host.requestUpdate();try{return await o()}finally{this.pendingCommands.delete(e),this.host.isConnected!==!1&&this.host.requestUpdate()}}}setFieldError(e,o){let i=String(e||"").trim();if(!i)return;let s=String(o||"").trim();if(!s){this.clearFieldError(i);return}this.fieldErrors[i]!==s&&(this.fieldErrors={...this.fieldErrors,[i]:s},this.host.requestUpdate())}clearFieldError(e){if(e===void 0){if(Object.keys(this.fieldErrors).length===0)return;this.fieldErrors={},this.host.requestUpdate();return}let o=String(e||"").trim();if(!o||!(o in this.fieldErrors))return;let i={...this.fieldErrors};delete i[o],this.fieldErrors=i,this.host.requestUpdate()}isDevicePrefManagedByGroup(e){return this.entity.isDevicePrefManagedByGroup(e)}showSavedToast(){this.showToast(this.t("shell.saved_status"),!1,vl)}pauseToastTimer(){this.toastPaused=!0,this.toastTimer&&(clearTimeout(this.toastTimer),this.toastTimer=null)}resumeToastTimer(){this.toastPaused=!1,this.toastPendingAutoDismiss&&this.toastMessage&&!this.toastIsError&&!this.toastTimer&&this.host.isConnected!==!1&&(this.toastTimer=setTimeout(()=>{this.toastTimer=null,this.toastPendingAutoDismiss=!1,this.toastMessage="",this.host.requestUpdate()},this.toastDurationMs))}dismissToast(){this.toastTimer&&(clearTimeout(this.toastTimer),this.toastTimer=null),this.toastPaused=!1,this.toastPendingAutoDismiss=!1,this.toastMessage="",this.toastIsError=!1,this.toastBypassModal=!1,this.host.requestUpdate()}shouldIncludeLogs(){return this.currentScope==="system"&&this.currentViewId==="system_tools"&&this.logsOpen&&this.can("logs.read")}get pageTitle(){let e=vs[this.currentViewId]||"view.select_device_prompt";return this.t(e)}get pageSubtitle(){return this.currentScope==="device"&&this.deviceSelected&&this.currentViewId!=="select_device_prompt"&&this.currentViewId!=="discovered_devices"?this.state?.subentry_id===this.activeSubentryId&&this.state.title?this.state.title:this.state?.system_devices?.find(o=>o.subentry_id===this.activeSubentryId)?.title||"":""}get hasDeviceSecurityPin(){return!!this.state?.config?.has_device_security_pin}get hasSystemSecurityPin(){return!!this.state?.has_security_pin}get hasConfiguredSecurityPin(){return!!(this.hasDeviceSecurityPin||this.state?.config?.has_security_pin||this.hasSystemSecurityPin)}get hasOpenModal(){return!!(this.confirmModal.open||this.resetModal.open||this.addBleModal.open||this.colorWheelModal.open||this.saveGroupModal.open||this.appConfigModal.open||this.cameraConfigModal.open||this.shortcutModal.open||this.photoUploadModal.open||this.photoEditModal.open||this.mediaImportModal.open||this.photoPickerModal.open)}deviceHasView(e){return Ks(this,e)}onActiveDeviceChanged(e,o,i){Xs(this,e,o,i)}applyRoute(e,o){Zs(this,this.routingRt,e,o)}redirectInvalidDeviceRoute(e){Qs(this,e)}syncUrl(e=!1){Js(this,this.routingRt,e)}openDevicesLanding(){er(this)}openDiscoveredDevices(e=""){tr(this,e)}openDevicesWithCategory(e){this.deviceCategoryFilter=e,this.openDevicesLanding()}setScope(e,o){or(this,e,o)}switchView(e){ir(this,e)}openSystemSection(e,o="",i){this.switchView(e),this.applySectionHandoff(o,i)}openDeviceSection(e,o="",i){this.switchView(e),this.applySectionHandoff(o,i)}openManageGroups(e=""){let o=String(e||"").trim();if(o==="custom"){this.openSystemSection("system_sync","group-box-custom");return}if(o){this.openGroupIds.add(o),this.openSystemSection("system_sync",`group-box-${o}`);return}this.openSystemSection("system_sync")}async switchSystemDevice(e,o="dashboard"){await sr(this,e,o)}async switchToSiblingDevice(e){let o=String(e||"").trim();if(!o||o===this.activeSubentryId)return;let i=this.currentScope==="device"&&this.currentViewId!=="select_device_prompt"&&this.currentViewId!=="discovered_devices"?this.currentViewId:"dashboard";await this.switchSystemDevice(o,i)}openHaPage(e){fe(e,!1)}openDeviceInHa(e=!1){rr(this,e)}toggleParentHaSidebar(){this.host.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}teardownSubscription(){this.sub.teardownSubscription()}desiredSubscriptionKey(){return this.sub.desiredSubscriptionKey()}async ensureSubscription(e=!1){await this.sub.ensureSubscription(e)}async refreshState(e){await this.sub.refreshState(e)}async refreshPartialSections(e,o){await this.sub.refreshPartialSections(e,o)}async refreshLogsOnly(){await this.sub.refreshPartialSections(["system_log"],{notifyError:!0})}patchState(e){this.sub.patchState(e)}applyBleSurveyDelta(e){this.sub.applyBleSurveyDelta(e)}ingestPayload(e,o){this.sub.ingestPayload(e,o)}toggleDiscoveredBlePause(e){this.sub.toggleDiscoveredBlePause(e)}evictAdoptedBleCandidate(e){this.sub.evictAdoptedBleCandidate(e)}ensureDefaultSurveyDevice(){this.sub.ensureDefaultSurveyDevice()}ensureDefaultDoorbellTester(){this.sub.ensureDefaultDoorbellTester()}ensureValidBatchTargetFilter(){this.sub.ensureValidBatchTargetFilter()}};function Up(t){if(t.currentScope!=="system"){let e=t.entity.getPref("time_format")?.value??t.state?.config?.time_format,o=e!=null?String(e).trim():"";if(o)return o.startsWith("24")}return Ms(t.hass).startsWith("24")}function yl(t){let e=2166136261;for(let i=0;i<t.length;i+=1)e^=t.charCodeAt(i),e=Math.imul(e,16777619)>>>0;let o=t.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"").slice(0,28);return o?`${o}-${e.toString(36)}`:`z${e.toString(36)}`}function zp(t){if(!t.hasDescription)return"";if(t.descId)return t.descId;if(t.forId)return`${t.forId}-desc`;if(t.id)return`${t.id}-desc`;let e=t.scopeKey?`${t.scopeKey}:${t.label||"setting"}`:t.label||"setting";return`row-desc-${yl(e)}`}var Ni=class extends Z{wiredContainer=null;wiredTarget=null;wiredDescId="";microtaskPending=!1;constructor(e){if(super(e),e.type!==N.ELEMENT)throw new Error("autoWireDescribedBy() must be used as an element directive")}render(e){return M}update(e,[o]){let i=e.element;if(!o||!i)return this.wiredContainer=null,this.wiredTarget=null,this.wiredDescId="",I;if(this.wiredContainer===i&&this.wiredDescId===o&&this.wiredTarget&&this.wiredTarget.isConnected&&i.contains(this.wiredTarget)&&this.wiredTarget.hasAttribute("aria-describedby"))return I;let s=()=>{let r=i.querySelector("input:not([type='hidden']), select, textarea, [role='combobox'], latter-entity-combobox, latter-sortable-list")??i.querySelector("[role='group'], button:not([tabindex='-1'])");if(!r)return!1;let n=r.tagName.toLowerCase();if(n==="latter-entity-combobox"||n==="latter-sortable-list"){let l=typeof i.getRootNode=="function"?i.getRootNode():null,u=((l&&typeof l.getElementById=="function"?l.getElementById(o):null)?.textContent||"").replace(/\s+/g," ").trim();return r.descriptionText=u,this.wiredContainer=i,this.wiredTarget=r,this.wiredDescId=o,!0}let a=r.getAttribute("aria-describedby");return a?this.wiredTarget===r&&this.wiredDescId&&a===this.wiredDescId&&this.wiredDescId!==o&&r.setAttribute("aria-describedby",o):r.setAttribute("aria-describedby",o),this.wiredContainer=i,this.wiredTarget=r,this.wiredDescId=o,!0};return s()?I:(this.microtaskPending||(this.microtaskPending=!0,queueMicrotask(()=>{this.microtaskPending=!1,i.isConnected&&s()})),I)}},Fp=ne(Ni);function $p(t,e,o,i,s){let r=!!(o&&typeof o=="object"),n=r?o.emptyOptionLabel:o,a=r?o.overlay:i,l=r?o.includeEmptyOption??!0:s??!0,c=String(e||""),u=t||[],d=!c||u.some(h=>h.id===c),m=n??R("common.none_option",void 0,a),p=[];l&&p.push(se`<option value="" .selected=${mt(c==="")}>${m}</option>`),c&&!d&&p.push(se`<option value=${c} .selected=${mt(!0)}>
        ${R("common.missing_suffix",{id:c},a)}
      </option>`);for(let h of u)p.push(se`<option value=${h.id} .selected=${mt(h.id===c)}>${h.name||h.id}</option>`);return p}function Hp(t){return se`<svg viewBox="0 0 24 24" aria-hidden="true"><path d=${t}></path></svg>`}function qp(t,e){return se`<button
    type="button"
    aria-label=${t}
    @click=${e}
    class="btn-icon danger"
  >
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M9 3v1H4v2h1v13a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V6h1V4h-5V3H9m0 5h2v9H9V8m4 0h2v9h-2V8Z" />
    </svg>
  </button>`}function Gp(t){return t.key==="Enter"&&!t.isComposing&&t.keyCode!==229}function Vp(t,e,o,i,s){if(t.key!=="ArrowLeft"&&t.key!=="ArrowRight"&&t.key!=="ArrowUp"&&t.key!=="ArrowDown"&&t.key!=="Home"&&t.key!=="End"||e.length===0)return;t.preventDefault();let r=t.currentTarget,n=(t.key==="ArrowLeft"||t.key==="ArrowRight")&&r&&typeof getComputedStyle=="function"&&getComputedStyle(r).direction==="rtl",a=Math.max(0,e.indexOf(o)),l=a;t.key==="Home"?l=0:t.key==="End"?l=e.length-1:l=t.key==="ArrowUp"||!n&&t.key==="ArrowLeft"||n&&t.key==="ArrowRight"?(a-1+e.length)%e.length:(a+1)%e.length;let c=e[l];if(c===void 0)return;i(c);let u=r?.closest('[role="radiogroup"]')??r?.parentElement;if(!u)return;let d=s?s(c):"";requestAnimationFrame(()=>{(d?u.querySelector(d):u.querySelectorAll('[role="radio"]')[l])?.focus()})}var Po=new WeakMap;function Fn(t,e,o){let i=t.getBoundingClientRect();return i.width===0&&i.height===0?!1:e<i.left||e>i.right||o<i.top||o>i.bottom}function Kp(t){let e=t.currentTarget;return e?.dataset.suspendedByConfirm==="1"?(delete e.dataset.suspendedByConfirm,!0):!1}function Wp(t,e){return{onCancel:o=>{o.preventDefault(),e?.()||t()},onPointerDown:o=>{let i=o.currentTarget,s=o;i&&Po.set(i,o.target===i&&Fn(i,s.clientX,s.clientY))},onClick:o=>{let i=o.currentTarget;if(!i||i.open===!1||e?.())return;let s=o,r=Po.has(i)?Po.get(i)===!0:!1;Po.delete(i),r&&o.target===i&&Fn(i,s.clientX,s.clientY)&&t()}}}function jp(t){return se`<svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      class="external-link-icon"
    >
      <path d="M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z" />
    </svg><span class="sr-only"> (${t})</span>`}function Yp(t,e,o){let i=t.deviceSortField===e,s=i?t.deviceSortAsc?"ascending":"descending":M,r=i?t.deviceSortAsc?" \u25B2":" \u25BC":"";return se`<th scope="col" aria-sort=${s}>
    <button type="button" @click=${()=>{t.deviceSortField===e?t.deviceSortAsc=!t.deviceSortAsc:(t.deviceSortField=e,t.deviceSortAsc=!0),t.host.requestUpdate()}} class="sort-btn">${o}<span aria-hidden="true">${r}</span></button>
  </th>`}export{C as a,T as b,Lt as c,Eo as d,Oo as e,Lo as f,rt as g,nt as h,qn as i,Bo as j,Gn as k,Vn as l,$ as m,No as n,Kn as o,Wn as p,jn as q,Yn as r,Xn as s,_a as t,$d as u,Hd as v,fa as w,qd as x,Gd as y,Vd as z,R as A,ys as B,bs as C,Kd as D,se as E,I as F,M as G,Re as H,N as I,ne as J,Z as K,mt as L,gd as M,_d as N,Ge as O,ht as P,ds as Q,cs as R,D as S,Ie as T,Sd as U,kd as V,xd as W,gt as X,O as Y,us as Z,ps as _,ms as $,Xt as aa,Zt as ba,Cd as ca,Ad as da,Td as ea,Pd as fa,Md as ga,Dd as ha,Rd as ia,Id as ja,gs as ka,Ed as la,Od as ma,Ld as na,Xd as oa,Ms as pa,Zd as qa,Qd as ra,Jd as sa,ai as ta,ec as ua,tc as va,oc as wa,Rs as xa,ic as ya,sc as za,rc as Aa,nc as Ba,_e as Ca,Pa as Da,ac as Ea,Os as Fa,lc as Ga,dc as Ha,to as Ia,cc as Ja,uc as Ka,pc as La,mc as Ma,hc as Na,Up as Oa,zp as Pa,Fp as Qa,$p as Ra,Hp as Sa,qp as Ta,Gp as Ua,Vp as Va,Kp as Wa,Wp as Xa,jp as Ya,Yp as Za,fc as _a,Ls as $a,Bs as ab,Ns as bb,Us as cb,zs as db,Ra as eb,Lc as fb,Fs as gb,$s as hb,oo as ib,vt as jb,Ia as kb,Uc as lb,zc as mb,Ea as nb,q as ob,J as pb,Oa as qb,St as rb,Sr as sb,nu as tb,ue as ub,au as vb,Ga as wb,pe as xb,Xe as yb,lu as zb,du as Ab,Ar as Bb,Ka as Cb,Jr as Db,wu as Eb,Su as Fb,Je as Gb,Ru as Hb,Iu as Ib,Qa as Jb,Fe as Kb,Eu as Lb,Oi as Mb,Ou as Nb,dl as Ob,cl as Pb,H as Qb,zn as Rb};
/*! Bundled license information:

lit-html/lit-html.js:
@lit/reactive-element/reactive-element.js:
lit-element/lit-element.js:
lit-html/directive.js:
lit-html/async-directive.js:
lit-html/directives/repeat.js:
  (**
   * @license
   * Copyright 2017 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

@lit/reactive-element/css-tag.js:
  (**
   * @license
   * Copyright 2019 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

lit-html/directive-helpers.js:
lit-html/directives/live.js:
  (**
   * @license
   * Copyright 2020 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

lit-html/is-server.js:
  (**
   * @license
   * Copyright 2022 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)
*/
