-- Base commune : profil voiture officiel d'OSRM, avec les noms de rues en français si OSM les fournit.
package.path = '/opt/?.lua;' .. package.path
local voiture = dofile('/opt/car.lua')
local process_way = voiture.process_way

voiture.process_way = function(profile, way, result, relations)
  process_way(profile, way, result, relations)
  local nom = way:get_value_by_key('name:fr')
  if nom and nom ~= '' then result.name = nom end
end

return voiture
