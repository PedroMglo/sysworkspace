"""Exercise actual QML helpers with synthetic services, never the live desktop."""
import json
from pathlib import Path
import subprocess
import unittest

SOURCE = (Path(__file__).resolve().parents[1]
          / 'home/.config/DankMaterialShell/plugins/MochiSpace/MochiSpace.qml').read_text()
SYSTEM_SOURCE = (Path(__file__).resolve().parents[1]
                 / 'home/.config/DankMaterialShell/plugins/MochiSpace/MochiSystem.qml').read_text()


def function(name, source=SOURCE):
    start = source.index('function ' + name + '(')
    first = source.index('{', start)
    depth = 1
    end = first + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def run(body):
    setup = '''
const root={pluginId:'mochiSpace',weatherHeld:false,fusionLoaded:false,fusionIntent:null,leaseOwner:'',retiredLeaseOwners:[]}, calls=[];
let storedIntent=null,leaseRestarts=0;
const PluginService={loadPluginData:()=>storedIntent,savePluginData:(id,key,value)=>{storedIntent=JSON.parse(JSON.stringify(value));}};
const fusionLease={running:false,start(){this.running=true;},restart(){this.running=true;leaseRestarts++;},stop(){this.running=false;}};
let bar={id:'main',island:true,noBackground:false,transparency:1,centerWidgets:['music','clock','weather'],leftWidgets:['user-left'],rightWidgets:['user-right'],custom:'preserve'};
const SettingsData={weatherEnabled:true,useFahrenheit:false,getBarConfig:id=>id==='main'?bar:null,updateBarConfig:(id,patch)=>{calls.push(patch);bar={...bar,...patch};}};
const MprisController={activePlayer:{isPlaying:true,trackArtist:'Artist',privateToken:'never'},stableTitle:'Title',stableArtist:'Artist',displayTrackTitle:p=>'Fallback'};
const NotificationService={unreadCount:0,notifications:['private body']};
let refs=0;const WeatherService={addRef:()=>refs++,removeRef:()=>refs--,weather:{available:true,temp:18,tempF:64.4,wCode:0,privateCoordinates:[1,2]},getWeatherCondition:code=>'Clear sky'};
const weatherLease={restart:()=>{}};
// Synthetic future own-UI readiness; the production shortcut bridge has no such proof.
const systemControls={status:()=>({ownUiComplete:true,disks:{available:true},recording:{available:true},tray:[]})};
'''
    script = setup + '\n' + '\n'.join(
        'root.' + name + '=' + function(name) + ';'
        for name in ('releaseWeather', 'isMochiLane', 'barSections', 'loadFusionIntent',
                     'rememberFusion', 'fusionTargetAllowed', 'setFusion', 'applyFusion',
                     'setSystemFusion', 'applySystemFusion', 'restoreNativeFusion',
                     'validLeaseOwner', 'renewFusionLease', 'releaseFusionLease',
                     'systemStatus')) + '\n' + body
    result = subprocess.run(['node', '--input-type=commonjs', '-e', script],
                            capture_output=True, text=True, check=True, timeout=10)
    return json.loads(result.stdout)


def run_system(body):
    setup = '''
const calls=[],screen={name:'synthetic'},root={trayNonce:'1000-42',traySerial:0,trayHandles:new Map()};
const Quickshell={screens:[screen]},CompositorService={getFocusedScreen:()=>screen};
const first={id:'same',tooltipTitle:'App',hasMenu:true,onlyMenu:false,activate:()=>calls.push('first')};
const second={id:'same',tooltipTitle:'App',hasMenu:true,onlyMenu:true,activate:()=>calls.push('second')};
const SystemTray={items:{values:[first,second]}};
const SettingsData={controlCenterWidgets:[{id:'wifi',enabled:true},{id:'bluetooth',enabled:true},{id:'audioOutput',enabled:true},{id:'plugin_gravacao',enabled:true}]};
const panel={expandedSection:'',shouldBeVisible:false,open(){this.shouldBeVisible=true;this.expandedSection='';this.expandedWidgetIndex=-1;calls.push('open');},close(){this.shouldBeVisible=false;calls.push('close');}};
const PopoutService={controlCenterLoader:{active:false,item:panel},clipboardHistoryModal:{show:()=>calls.push('clipboard')}};
const toolbox={visible:false},toolboxAxis={};
const nativeTray={currentTrayMenu:null,showForTrayItem(item){this.currentTrayMenu={showMenu:true};calls.push(item===second?'second-menu':'first-menu');}};
const disks={closePopout:()=>{},triggerPopout:()=>calls.push('disks')};
root.disks=disks;
const capture={pronto:false,gravando:false};
const NetworkService={networkAvailable:true,wifiAvailable:true,wifiEnabled:true,wifiConnected:true,currentWifiSSID:'Rede',wifiSignalStrength:70,ethernetConnected:false,password:'never'};
const BluetoothService={available:true,enabled:true,devices:{values:[{name:'Headphones',connected:true,address:'never'}]}};
const BatteryService={batteryAvailable:true,hasBatteryReading:true,batteryLevel:63,isCharging:false,isPluggedIn:false};
const AudioService={sink:{audio:{volume:0,muted:true},description:'Saída'},source:null};
const ClipboardService={clipboardAvailable:true,entries:['never']};
const PluginService={pluginWidgetComponents:{udiskieMenu:{}}};
'''
    script = setup + '\n' + '\n'.join(
        'root.' + name + '=' + function(name, SYSTEM_SOURCE) + ';'
        for name in ('selectScreen', 'trayEntries', 'status', 'positionPanel', 'openQuickSettings', 'toggleQuickSettings', 'openControl', 'open', 'close', 'trayAction')) + '\n' + body
    result = subprocess.run(['node', '--input-type=commonjs', '-e', script],
                            capture_output=True, text=True, check=True, timeout=10)
    return json.loads(result.stdout)


class SystemCenterTests(unittest.TestCase):
    def test_expiry_restores_native_controls_and_blocks_then_new_launch_reclaims(self):
        value = run('''
bar.rightWidgets=['gravacao','systemTray','udiskieMenu',{id:'clipboard',enabled:true},{id:'notificationButton',enabled:true},{id:'battery',enabled:true},{id:'controlCenterButton',enabled:true}];
const original=JSON.parse(JSON.stringify(bar.rightWidgets));
root.setFusion('main',true);root.setSystemFusion('main',true);root.renewFusionLease('coucou-1-100');
fusionLease.stop();root.restoreNativeFusion();const fallback=JSON.parse(JSON.stringify(bar));
const desired=JSON.parse(JSON.stringify(storedIntent));
root.fusionLoaded=false;root.fusionIntent=null;root.leaseOwner='';root.loadFusionIntent();
root.restoreNativeFusion();const afterRestart=JSON.parse(JSON.stringify(bar));
root.renewFusionLease('coucou-2-101');
console.log(JSON.stringify({original,fallback,afterRestart,desired,bar,patches:calls}));
''')
        self.assertEqual(value['fallback']['centerWidgets'], ['music', 'clock', 'weather'])
        self.assertEqual(value['fallback']['rightWidgets'], value['original'])
        self.assertFalse(value['fallback']['island'])
        self.assertFalse(value['fallback']['noBackground'])
        self.assertEqual(value['fallback']['transparency'], 0)
        self.assertEqual(value['fallback']['leftWidgets'], ['user-left'])
        self.assertEqual(value['fallback']['custom'], 'preserve')
        self.assertEqual(value['afterRestart'], value['fallback'])
        self.assertTrue(value['desired']['center'])
        self.assertTrue(value['desired']['system'])
        self.assertEqual(value['bar']['rightWidgets'], value['original'][:-1])
        self.assertEqual(value['bar']['centerWidgets'], [{'id': 'spacer', 'enabled': True, 'size': 612}])

    def test_status_diagnostics_cannot_claim_or_extend_the_fusion_lease(self):
        value = run('''
root.setFusion('main',true);fusionLease.stop();root.restoreNativeFusion();
const before=JSON.parse(JSON.stringify(bar));root.systemStatus();root.systemStatus();
console.log(JSON.stringify({before,bar,leaseRestarts,running:fusionLease.running,owner:root.leaseOwner}));
''')
        self.assertEqual(value['bar'], value['before'])
        self.assertEqual(value['leaseRestarts'], 0)
        self.assertFalse(value['running'])
        self.assertEqual(value['owner'], '')

    def test_release_retires_the_owner_and_delayed_requests_cannot_hide_fallback(self):
        value = run('''
root.setFusion('main',true);root.renewFusionLease('coucou-1-100');
const release=root.releaseFusionLease('coucou-1-100'),fallback=JSON.parse(JSON.stringify(bar));
const late=JSON.parse(root.renewFusionLease('coucou-1-100'));
const afterLate=JSON.parse(JSON.stringify(bar));root.renewFusionLease('coucou-2-101');
const current=JSON.parse(JSON.stringify(bar)),oldRelease=root.releaseFusionLease('coucou-1-100');
console.log(JSON.stringify({release,fallback,late,afterLate,current,bar,oldRelease,running:fusionLease.running}));
''')
        self.assertEqual(value['release'], 'PETS_SYSTEM_LEASE_RELEASED')
        self.assertFalse(value['late']['available'])
        self.assertEqual(value['fallback'], value['afterLate'])
        self.assertEqual(value['oldRelease'], 'PETS_SYSTEM_LEASE_STALE')
        self.assertEqual(value['current'], value['bar'])
        self.assertTrue(value['running'])

    def test_release_before_first_delivery_prevents_the_delayed_first_claim(self):
        value = run('''
root.setFusion('main',true);const result=root.releaseFusionLease('coucou-1-100');
const before=JSON.parse(JSON.stringify(bar));const late=JSON.parse(root.renewFusionLease('coucou-1-100'));
console.log(JSON.stringify({result,before,bar,late,running:fusionLease.running}));
''')
        self.assertEqual(value['result'], 'PETS_SYSTEM_LEASE_RELEASED')
        self.assertEqual(value['before'], value['bar'])
        self.assertFalse(value['late']['available'])
        self.assertFalse(value['running'])

    def test_customised_layouts_end_only_the_conflicting_scope_without_overwrite(self):
        value = run('''
bar.rightWidgets=['gravacao','systemTray','udiskieMenu',{id:'clipboard',enabled:true},{id:'notificationButton',enabled:true},{id:'battery',enabled:true},{id:'controlCenterButton',enabled:true}];
root.setFusion('main',true);root.setSystemFusion('main',true);
bar.centerWidgets=['user-clock'];bar.rightWidgets=['user-tray'];bar.custom='later';
const before=JSON.parse(JSON.stringify(bar));root.restoreNativeFusion();root.renewFusionLease('coucou-1-100');
console.log(JSON.stringify({before,bar,intent:storedIntent}));
''')
        self.assertEqual(value['before'], value['bar'])
        self.assertFalse(value['intent']['center'])
        self.assertFalse(value['intent']['system'])

    def test_explicit_disable_is_persisted_and_never_reenabled_by_the_lease(self):
        value = run('''
root.setFusion('main',true);root.renewFusionLease('coucou-1-100');root.setFusion('main',false);
const before=JSON.parse(JSON.stringify(bar));root.renewFusionLease('coucou-1-100');
console.log(JSON.stringify({before,bar,intent:storedIntent}));
''')
        self.assertEqual(value['before'], value['bar'])
        self.assertFalse(value['intent']['center'])

    def test_an_active_intent_cannot_be_redirected_to_another_bar(self):
        value = run('''
root.setFusion('main',true);const before=JSON.parse(JSON.stringify(storedIntent));
const result=root.setSystemFusion('other',true);
console.log(JSON.stringify({result,before,intent:storedIntent}));
''')
        self.assertEqual(value['result'], 'SYSTEM_FUSION_CONFLICT')
        self.assertEqual(value['before'], value['intent'])

    def test_invalid_persisted_intent_and_invalid_lease_do_not_change_the_bar(self):
        value = run('''
storedIntent={version:1,barId:'../main',center:true,system:true};
const before=JSON.parse(JSON.stringify(bar));root.loadFusionIntent();root.restoreNativeFusion();
const bad=JSON.parse(root.renewFusionLease('anything;command'));
console.log(JSON.stringify({before,bar,bad,intent:root.fusionIntent,leaseRestarts}));
''')
        self.assertEqual(value['before'], value['bar'])
        self.assertFalse(value['bad']['available'])
        self.assertFalse(value['intent']['center'])
        self.assertFalse(value['intent']['system'])
        self.assertEqual(value['leaseRestarts'], 0)

    def test_unready_system_replacement_keeps_intent_and_native_controls_until_retry(self):
        value = run('''
bar.rightWidgets=['gravacao','systemTray','udiskieMenu',{id:'clipboard',enabled:true},{id:'notificationButton',enabled:true},{id:'battery',enabled:true},{id:'controlCenterButton',enabled:true}];
root.setSystemFusion('main',true);root.restoreNativeFusion();
const status=systemControls.status;systemControls.status=()=>({disks:{available:false},recording:{available:true},tray:[]});
root.renewFusionLease('coucou-1-100');const native=bar.rightWidgets.length,intent=storedIntent.system;
systemControls.status=status;root.renewFusionLease('coucou-1-100');
console.log(JSON.stringify({native,intent,retired:bar.rightWidgets.length}));
''')
        self.assertEqual(value, {'native': 7, 'intent': True, 'retired': 6})

    def test_quick_settings_shortcut_keeps_native_toggle_after_legacy_button_removal(self):
        value = run_system('''
SettingsData.controlCenterWidgets=[];
const opened=root.toggleQuickSettings(),closed=root.toggleQuickSettings(),again=root.toggleQuickSettings();
console.log(JSON.stringify({opened,closed,again,calls,visible:panel.shouldBeVisible}));
''')
        self.assertEqual(value['opened'], 'PETS_SYSTEM_OPEN_SUCCESS')
        self.assertEqual(value['closed'], 'PETS_SYSTEM_CLOSE_SUCCESS')
        self.assertEqual(value['again'], 'PETS_SYSTEM_OPEN_SUCCESS')
        self.assertEqual(value['calls'], ['open', 'close', 'open'])
        self.assertTrue(value['visible'])

    def test_quick_settings_opens_without_a_legacy_bar_button_or_configured_grid(self):
        value = run_system('''
SettingsData.controlCenterWidgets=[];
const result=root.open('quick-settings'),visible=panel.shouldBeVisible;
const closed=root.close();
console.log(JSON.stringify({result,visible,closed,calls,finallyVisible:panel.shouldBeVisible}));
''')
        self.assertEqual(value['result'], 'PETS_SYSTEM_OPEN_SUCCESS')
        self.assertTrue(value['visible'])
        self.assertEqual(value['closed'], 'PETS_SYSTEM_CLOSE_SUCCESS')
        self.assertEqual(value['calls'], ['open', 'close'])
        self.assertFalse(value['finallyVisible'])

    def test_own_ui_cutover_only_retires_control_center_and_preserves_indicators(self):
        value = run('''
bar.rightWidgets=['gravacao','systemTray','udiskieMenu',{id:'clipboard',enabled:true},{id:'notificationButton',enabled:true},{id:'battery',enabled:true},{id:'controlCenterButton',enabled:true}];
const original=bar.rightWidgets;
const first=root.setSystemFusion('main',true),again=root.setSystemFusion('main',true);
bar.custom='later';const back=root.setSystemFusion('main',false);
console.log(JSON.stringify({first,again,back,original,bar,patches:calls}));
''')
        self.assertEqual(value['first'], 'SYSTEM_FUSION_REQUESTED')
        self.assertEqual(value['again'], 'SYSTEM_FUSION_UNCHANGED')
        self.assertEqual(value['back'], 'SYSTEM_FUSION_REQUESTED')
        self.assertEqual(value['bar']['rightWidgets'], value['original'])
        self.assertEqual(value['patches'], [{'rightWidgets': value['original'][:-1]}, {'rightWidgets': value['original']}])
        self.assertEqual(value['bar']['custom'], 'later')
        self.assertEqual(value['bar']['leftWidgets'], ['user-left'])

    def test_native_panel_shortcuts_never_prove_own_ui_readiness(self):
        value = run('''
bar.rightWidgets=['gravacao','systemTray','udiskieMenu',{id:'clipboard',enabled:true},{id:'notificationButton',enabled:true},{id:'battery',enabled:true},{id:'controlCenterButton',enabled:true}];
const original=JSON.parse(JSON.stringify(bar));
systemControls.status=()=>({disks:{available:true},recording:{available:true},tray:[]});
const result=root.setSystemFusion('main',true);
console.log(JSON.stringify({result,original,bar,writes:calls.length,intent:storedIntent}));
''')
        self.assertEqual(value['result'], 'SYSTEM_FUSION_UNAVAILABLE')
        self.assertEqual(value['bar'], value['original'])
        self.assertEqual(value['writes'], 0)
        self.assertIsNone(value['intent'])

    def test_legacy_empty_right_list_can_be_recovered_without_touching_other_fields(self):
        value = run('''
bar.rightWidgets=[];
const result=root.setSystemFusion('main',false);
console.log(JSON.stringify({result,bar,patches:calls}));
''')
        self.assertEqual(value['result'], 'SYSTEM_FUSION_REQUESTED')
        self.assertEqual(value['bar']['rightWidgets'], [
            'gravacao', 'systemTray', 'udiskieMenu',
            {'id': 'clipboard', 'enabled': True},
            {'id': 'notificationButton', 'enabled': True},
            {'id': 'battery', 'enabled': True},
            {'id': 'controlCenterButton', 'enabled': True},
        ])
        self.assertEqual(value['bar']['leftWidgets'], ['user-left'])
        self.assertEqual(value['bar']['custom'], 'preserve')
        self.assertEqual(list(value['patches'][0]), ['rightWidgets'])

    def test_system_cutover_refuses_custom_side_widgets_and_unready_replacements(self):
        value = run('''
const conflict=root.setSystemFusion('main',true);
bar.rightWidgets=['gravacao','systemTray','udiskieMenu',{id:'clipboard',enabled:true},{id:'notificationButton',enabled:true},{id:'battery',enabled:true},{id:'controlCenterButton',enabled:true}];
systemControls.status=()=>({disks:{available:false},recording:{available:true},tray:[]});
const unavailable=root.setSystemFusion('main',true);
console.log(JSON.stringify({conflict,unavailable,writes:calls.length,widgets:bar.rightWidgets.length}));
''')
        self.assertEqual(value['conflict'], 'SYSTEM_FUSION_CONFLICT')
        self.assertEqual(value['unavailable'], 'SYSTEM_FUSION_UNAVAILABLE')
        self.assertEqual(value['writes'], 0)
        self.assertEqual(value['widgets'], 7)

    def test_system_snapshot_has_real_zero_and_unknown_values_without_private_contents(self):
        value = run_system('console.log(JSON.stringify(root.status()));')
        self.assertEqual(value['audio']['volume'], 0)
        self.assertIsNone(value['audio']['micMuted'])
        self.assertIsNone(value['recording']['active'])
        self.assertEqual(value['network']['ssid'], 'Rede')
        self.assertEqual(value['bluetooth']['connectedNames'], ['Headphones'])
        self.assertNotIn('never', json.dumps(value))

    def test_wired_network_is_connected_even_when_wifi_is_off(self):
        value = run_system('''
NetworkService.wifiEnabled=false;NetworkService.wifiConnected=false;NetworkService.ethernetConnected=true;
console.log(JSON.stringify(root.status().network));
''')
        self.assertTrue(value['available'])
        self.assertTrue(value['connected'])
        self.assertFalse(value['enabled'])
        self.assertTrue(value['ethernet'])
        self.assertIsNone(value['ssid'])

    def test_close_only_dismisses_the_unchanged_system_panel_opened_by_the_bridge(self):
        value = run_system('''
root.open('wifi');const closed=root.close();
root.open('wifi');panel.expandedSection='user-other-section';root.close();
console.log(JSON.stringify({closed,calls,stillOpen:panel.shouldBeVisible,section:panel.expandedSection}));
''')
        self.assertEqual(value['closed'], 'PETS_SYSTEM_CLOSE_SUCCESS')
        self.assertEqual(value['calls'], ['open', 'close', 'open'])
        self.assertTrue(value['stillOpen'])
        self.assertEqual(value['section'], 'user-other-section')

    def test_duplicate_native_tray_names_have_stable_exact_handles_and_stale_handles_fail(self):
        value = run_system('''
const initial=root.trayEntries(),again=root.trayEntries();
const menu=root.trayAction(initial[1].id,'activate');
SystemTray.items.values=[second];const gone=root.trayAction(initial[0].id,'activate');
root.trayEntries();console.log(JSON.stringify({initial,again,menu,gone,calls,retained:root.trayHandles.size}));
''')
        self.assertEqual(value['initial'], value['again'])
        self.assertNotEqual(value['initial'][0]['id'], value['initial'][1]['id'])
        self.assertEqual(value['calls'], ['second-menu'])
        self.assertEqual(value['menu'], 'PETS_SYSTEM_TRAY_SUCCESS')
        self.assertEqual(value['gone'], 'PETS_SYSTEM_TRAY_GONE')
        self.assertEqual(value['retained'], 1)

    def test_system_routes_only_open_named_native_panels_and_never_toggle_devices(self):
        value = run_system('''
const invalid=root.open('wifi;command');
const wifi=root.open('wifi'),wifiSection=panel.expandedSection;
const bluetooth=root.open('bluetooth'),bluetoothSection=panel.expandedSection;
const audio=root.open('audio'),audioSection=panel.expandedSection;
const recording=root.open('recording'),recordingSection=panel.expandedSection;
const badTray=root.trayAction('org.private.bus','menu');
console.log(JSON.stringify({invalid,wifi,bluetooth,audio,recording,badTray,calls,sections:[wifiSection,bluetoothSection,audioSection,recordingSection],index:panel.expandedWidgetIndex}));
''')
        self.assertEqual(value['invalid'], 'PETS_SYSTEM_INVALID')
        self.assertEqual(value['badTray'], 'PETS_SYSTEM_TRAY_INVALID')
        self.assertEqual(value['calls'], ['open'] * 4)
        self.assertEqual(value['sections'], ['wifi', 'bluetooth', 'audioOutput', 'plugin_gravacao'])
        self.assertEqual(value['index'], 3)
        self.assertTrue(all(value[k] == 'PETS_SYSTEM_OPEN_SUCCESS'
                            for k in ('wifi', 'bluetooth', 'audio', 'recording')))

    def test_status_contains_only_values_already_displayed_by_native_widgets(self):
        value = run('console.log(JSON.stringify(root.systemStatus()));')
        self.assertEqual(value['media'], {'title': 'Title', 'artist': 'Artist', 'playing': True})
        self.assertEqual(value['weather'], {'label': 'Clear sky', 'temperature': 18, 'unit': '°C'})
        self.assertEqual(value['notifications'], 0)
        self.assertTrue(value['available'])
        self.assertEqual(value['bridgeVersion'], '2.1.0')
        self.assertNotIn('private', json.dumps(value))

    def test_unavailable_weather_is_not_a_fake_zero_and_units_follow_user_choice(self):
        value = run('''
SettingsData.useFahrenheit=true;const fahrenheit=root.systemStatus();
WeatherService.weather.available=false;MprisController.activePlayer=null;
console.log(JSON.stringify({fahrenheit,missing:root.systemStatus()}));
''')
        self.assertEqual(value['fahrenheit']['weather']['temperature'], 64.4)
        self.assertEqual(value['fahrenheit']['weather']['unit'], '°F')
        self.assertIsNone(value['missing']['weather'])
        self.assertIsNone(value['missing']['media'])

    def test_weather_reference_is_shared_and_released_when_consumer_leaves(self):
        value = run('''
root.systemStatus();root.systemStatus();const active=refs;
root.releaseWeather();root.releaseWeather();
console.log(JSON.stringify({active,released:refs}));
''')
        self.assertEqual(value, {'active': 1, 'released': 0})

    def test_native_migration_and_rollback_preserve_all_other_settings(self):
        value = run('''
const first=root.setFusion('main',true),again=root.setFusion('main',true);
bar.rightWidgets.push('later-user-widget');bar.custom='later';
const back=root.setFusion('main',false);
console.log(JSON.stringify({first,again,back,bar,writes:calls.length}));
''')
        self.assertEqual(value['first'], 'FUSION_REQUESTED')
        self.assertEqual(value['again'], 'FUSION_UNCHANGED')
        self.assertEqual(value['back'], 'FUSION_REQUESTED')
        self.assertEqual(value['bar']['centerWidgets'], ['music', 'clock', 'weather'])
        self.assertEqual(value['bar']['leftWidgets'], ['user-left'])
        self.assertEqual(value['bar']['rightWidgets'], ['user-right', 'later-user-widget'])
        self.assertEqual(value['bar']['custom'], 'later')
        self.assertEqual(value['bar']['transparency'], 1)
        self.assertEqual(value['writes'], 2)

    def test_first_fusion_restores_native_blocks_and_clears_canvas(self):
        value = run('''
bar={...bar,island:false,noBackground:true,centerWidgets:[]};
const deployed={...bar};
const upgrade=root.setFusion('main',true),again=root.setFusion('main',true);
const upgraded={...bar};bar=deployed;const rollback=root.setFusion('main',false);
console.log(JSON.stringify({upgrade,again,upgraded,rollback,bar,patches:calls}));
''')
        self.assertEqual(value['upgrade'], 'FUSION_REQUESTED')
        self.assertEqual(value['again'], 'FUSION_UNCHANGED')
        self.assertEqual(value['patches'][0], {
            'centerWidgets': [{'id': 'spacer', 'enabled': True, 'size': 612}],
            'noBackground': False, 'transparency': 0})
        self.assertEqual(value['upgraded']['transparency'], 0)
        self.assertFalse(value['upgraded']['noBackground'])
        self.assertEqual(value['rollback'], 'FUSION_REQUESTED')
        self.assertEqual(value['bar']['transparency'], 1)
        self.assertTrue(value['bar']['island'])
        self.assertEqual(value['bar']['rightWidgets'], ['user-right'])

    def test_flat_transparent_deployment_restores_blocks_and_reserves_lane(self):
        value = run('''
bar={...bar,island:false,noBackground:true,centerWidgets:[],transparency:0};
const result=root.setFusion('main',true),again=root.setFusion('main',true);
console.log(JSON.stringify({result,again,bar,patches:calls}));
''')
        self.assertEqual(value['result'], 'FUSION_REQUESTED')
        self.assertEqual(value['again'], 'FUSION_UNCHANGED')
        self.assertEqual(value['patches'], [{
            'centerWidgets': [{'id': 'spacer', 'enabled': True, 'size': 612}],
            'noBackground': False}])
        self.assertEqual(value['bar']['transparency'], 0)
        self.assertFalse(value['bar']['noBackground'])
        self.assertEqual(value['bar']['leftWidgets'], ['user-left'])
        self.assertEqual(value['bar']['rightWidgets'], ['user-right'])

    def test_reserved_lane_keeps_side_blocks_and_is_not_a_visible_occupied_widget(self):
        value = run('''
root.setFusion('main',true);
const body={_leftSection:'left',_centerSection:'center',_rightSection:'right',barConfig:bar,_revealProgress:1,
    sectionRect:(section,center)=>({section,center})};
const fused=root.barSections(body);
body.barConfig={centerWidgets:[{id:'spacer',enabled:true,size:500}]};
console.log(JSON.stringify({fused,custom:root.barSections(body),widgets:bar.centerWidgets}));
''')
        self.assertEqual(value['fused'], [
            {'section': 'left', 'center': False}, {'section': 'right', 'center': False}])
        self.assertEqual(len(value['custom']), 3)
        self.assertEqual(value['custom'][1], {'section': 'center', 'center': True})
        self.assertEqual(value['widgets'], [{'id': 'spacer', 'enabled': True, 'size': 612}])

    def test_custom_bar_opacity_is_not_silently_replaced(self):
        value = run('''
bar.transparency=0.42;const result=root.setFusion('main',true);
console.log(JSON.stringify({result,bar,writes:calls.length}));
''')
        self.assertEqual(value['result'], 'FUSION_CONFLICT')
        self.assertEqual(value['bar']['transparency'], 0.42)
        self.assertEqual(value['writes'], 0)

    def test_unknown_layouts_and_invalid_targets_are_left_untouched(self):
        value = run('''
const invalid=root.setFusion('../main',true),missing=root.setFusion('other',true);
bar.centerWidgets.push('unreviewed-widget');const conflict=root.setFusion('main',true);
console.log(JSON.stringify({invalid,missing,conflict,bar,writes:calls.length}));
''')
        self.assertEqual(value['invalid'], 'FUSION_INVALID')
        self.assertEqual(value['missing'], 'FUSION_NOT_FOUND')
        self.assertEqual(value['conflict'], 'FUSION_CONFLICT')
        self.assertEqual(value['writes'], 0)
        self.assertIn('unreviewed-widget', value['bar']['centerWidgets'])


if __name__ == '__main__':
    unittest.main()
