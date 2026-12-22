-- Trajet le plus court : le poids à minimiser devient la distance.
local voiture = dofile('/profils/commun.lua')
local setup = voiture.setup

voiture.setup = function()
  local profil = setup()
  profil.properties.weight_name = 'distance'
  return profil
end

return voiture
