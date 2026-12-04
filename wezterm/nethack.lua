-- Shared WezTerm integration for the nethack-coach repo.
--
-- Add this to your wezterm.lua:
--
--   local ok, nh = pcall(dofile, wezterm.home_dir .. '/apps/nethack-coach/wezterm/nethack.lua')
--   if ok and type(nh) == 'function' then nh(config) end
--
-- The game itself runs on Windows and macOS; the only OS-specific piece is
-- which Python and NetHack binary nhcoach.py should use.
--
-- Pane keys (Nvim-like):
--   Alt+h / Alt+l   focus the pane left / right
--   Alt+j / Alt+k   focus the pane down / up
--   Ctrl+\          cycle panes (with two panes: toggle game <-> OpenCode)

local wezterm = require 'wezterm'

return function(config)
  local is_windows = wezterm.target_triple:find('windows') ~= nil
  local sep = is_windows and '\\' or '/'
  local root = wezterm.home_dir .. sep .. 'apps' .. sep .. 'nethack-coach'
  local script = root .. sep .. 'skills' .. sep .. 'nethack-coach' .. sep .. 'nhcoach.py'
  local python = is_windows and 'python.exe' or 'python3'

  local function add_key(key, mods, action, label)
    config.keys = config.keys or {}
    for _, binding in ipairs(config.keys) do
      local binding_mods = binding.mods or 'NONE'
      if binding.key == key and binding_mods == mods then
        wezterm.log_warn(
          'nethack-coach: ' .. label .. ' (' .. mods .. '+' .. key .. ') is already bound; not overriding'
        )
        return
      end
    end
    table.insert(config.keys, { key = key, mods = mods, action = action })
  end

  add_key('F5', 'NONE', wezterm.action.SpawnCommandInNewTab {
    cwd = wezterm.home_dir,
    args = { python, script, 'run' },
  }, 'launch')

  add_key('h', 'ALT', wezterm.action.ActivatePaneDirection 'Left', 'pane left')
  add_key('l', 'ALT', wezterm.action.ActivatePaneDirection 'Right', 'pane right')
  add_key('j', 'ALT', wezterm.action.ActivatePaneDirection 'Down', 'pane down')
  add_key('k', 'ALT', wezterm.action.ActivatePaneDirection 'Up', 'pane up')
  add_key('\\', 'CTRL', wezterm.action.ActivatePaneDirection 'Next', 'pane toggle')
end
