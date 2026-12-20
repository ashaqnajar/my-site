-- pandoc Lua filter: optionally drop the first N blocks, and let wide tables span both columns
local strip = 0
function Meta(m)
  if m.strip_leading then strip = tonumber(pandoc.utils.stringify(m.strip_leading)) or 0 end
end
function Pandoc(doc)
  if strip > 0 then
    local blocks = {}
    for i = strip + 1, #doc.blocks do blocks[#blocks + 1] = doc.blocks[i] end
    doc.blocks = blocks
  end
  return doc
end
function Table(el)
  if #el.colspecs > 4 then
    return pandoc.Div({el}, pandoc.Attr("", {"wide-table"}))
  end
end
return {{Meta = Meta}, {Pandoc = Pandoc}, {Table = Table}}
