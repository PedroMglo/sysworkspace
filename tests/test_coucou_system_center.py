"""Exercise actual QML helpers with synthetic services, never the live desktop."""
import json
from pathlib import Path
import subprocess
import unittest

SOURCE = (Path(__file__).resolve().parents[1]
          / 'home/.config/DankMaterialShell/plugins/MochiSpace/MochiSpace.qml').read_text()


def function(name):
    start = SOURCE.index('function ' + name + '(')
    first = SOURCE.index('{', start)
    depth = 1
    end = first + 1
    while depth:
        depth += (SOURCE[end] == '{') - (SOURCE[end] == '}')
        end += 1
    return SOURCE[start:end]


def run(body):
    setup = '''
const root={weatherHeld:false}, calls=[];
let bar={id:'main',island:true,noBackground:false,transparency:1,centerWidgets:['music','clock','weather'],leftWidgets:['user-left'],rightWidgets:['user-right'],custom:'preserve'};
const SettingsData={weatherEnabled:true,useFahrenheit:false,getBarConfig:id=>id==='main'?bar:null,updateBarConfig:(id,patch)=>{calls.push(patch);bar={...bar,...patch};}};
const MprisController={activePlayer:{isPlaying:true,trackArtist:'Artist',privateToken:'never'},stableTitle:'Title',stableArtist:'Artist',displayTrackTitle:p=>'Fallback'};
const NotificationService={unreadCount:0,notifications:['private body']};
let refs=0;const WeatherService={addRef:()=>refs++,removeRef:()=>refs--,weather:{available:true,temp:18,tempF:64.4,wCode:0,privateCoordinates:[1,2]},getWeatherCondition:code=>'Clear sky'};
const weatherLease={restart:()=>{}};
'''
    script = setup + '\n' + '\n'.join(
        'root.' + name + '=' + function(name) + ';'
        for name in ('releaseWeather', 'isMochiLane', 'barSections', 'setFusion', 'systemStatus')) + '\n' + body
    result = subprocess.run(['node', '--input-type=commonjs', '-e', script],
                            capture_output=True, text=True, check=True, timeout=10)
    return json.loads(result.stdout)


class SystemCenterTests(unittest.TestCase):
    def test_status_contains_only_values_already_displayed_by_native_widgets(self):
        value = run('console.log(JSON.stringify(root.systemStatus()));')
        self.assertEqual(value['media'], {'title': 'Title', 'artist': 'Artist', 'playing': True})
        self.assertEqual(value['weather'], {'label': 'Clear sky', 'temperature': 18, 'unit': '°C'})
        self.assertEqual(value['notifications'], 0)
        self.assertTrue(value['available'])
        self.assertEqual(value['bridgeVersion'], '1.5.0')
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
