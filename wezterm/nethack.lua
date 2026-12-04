-- Shared WezTerm integration for the nethack-coach repo.
--
-- Add this to your wezterm.lua:
--
--   local ok, nh = pcall(dofile, wezterm.home_dir .. '/apps/nethack-coach/wezterm/nethack.lua')
--   if ok and type(nh) == 'function' then nh(config) end
--
-- The game itself runs on Windows and macOS; the only OS-specific piece is
-- which Python and NetHack binary nhcoach.py should use.

local wezterm = require 'wezterm'

return function(config)
  local is_windows = wezterm.target_triple:find('windows') ~= nil
  local sep = is_windows and '\\' or '/'
  local root = wezterm.home_dir .. sep .. 'apps' .. sep .. 'nethack-coach'
  local script = root .. sep .. 'skills' .. sep .. 'nethack-coach' .. sep .. 'nhcoach.py'
  local python = is_windows and 'python.exe' or 'python3'

  config.keys = config.keys or {}
  for _, binding in ipairs(config.keys) do
    if binding.key == 'F5' and (binding.mods == 'NONE' or binding.mods == nil) then
      wezterm.log_warn('nethack-coach: F5 is already bound; not adding launch key')
      return
    end
  end

  table.insert(config.keys, {
    key = 'F5',
    mods = 'NONE',
    action = wezterm.action.SpawnCommandInNewTab {
      cwd = wezterm.home_dir,
      args = { python, script, 'run' },
    },
  })
end
