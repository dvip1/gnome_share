project('gnome-share', version: '0.1.0', license: 'GPL-3.0-or-later', meson_version: '>=1.0')
python = import('python').find_installation('python3')
app_id = 'io.github.dvip1.GnomeShare'
package_dir = get_option('datadir') / 'gnome-share'
install_subdir('src/gnome_share', install_dir: package_dir, exclude_directories: ['__pycache__'])
configure_file(
  input: 'data/gnome-share.in',
  output: 'gnome-share',
  configuration: {'PACKAGE_DIR': get_option('prefix') / package_dir},
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)
install_data('data/' + app_id + '.desktop', install_dir: get_option('datadir') / 'applications')
install_data('data/' + app_id + '.svg', install_dir: get_option('datadir') / 'icons/hicolor/scalable/apps')
test('client', python, args: ['-m', 'unittest', 'discover', '-s', meson.project_source_root() / 'tests'],
     env: {'PYTHONPATH': (meson.project_source_root() / 'src') + ':' + meson.project_source_root()})
