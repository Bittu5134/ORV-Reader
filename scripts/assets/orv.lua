--[[
ORV-Reader Pandoc filter. Used by scripts/build_web.py and scripts/build_epub.py.

Turns the ORV markers of the chapter Markdown into styled blocks:

  One line (one paragraph):
    !> [System message]               div.orv_system
    @> [Constellation's true voice]   div.orv_constellation
    #> 【Outer God's voice】          div.orv_outergod
    &> 「Quote, book passage」        div.orv_quote
    ?> Translator or editor note      div.orv_notice

  Several lines (fenced block):
    ::: system         (or constellation, outergod, quote, notice, window, box)
    first line

    second line
    :::

  In a "window" block, a first line written in [brackets] is the window title.

As in the old .txt chapters, every line is its own paragraph: a single line
break starts a new paragraph, and a line that starts with a marker starts a block.
See contributing.md for the full formatting guide.
]]

local MARKERS = {
  ["!>"] = "system",
  ["@>"] = "constellation",
  ["#>"] = "outergod",
  ["&>"] = "quote",
  ["?>"] = "notice",
}

local BLOCKS = {
  system = true,
  constellation = true,
  outergod = true,
  quote = true,
  notice = true,
  window = true,
  box = true,
}

local function is_space(el)
  return el and (el.t == "Space" or el.t == "SoftBreak")
end

-- If the inlines start with a marker, return the block kind and the inlines without it.
local function strip_marker(inlines)
  local first = inlines[1]
  if not first or first.t ~= "Str" then
    return nil
  end
  local kind = MARKERS[first.text:sub(1, 2)]
  if not kind then
    return nil
  end
  local out = pandoc.Inlines({})
  local rest = first.text:sub(3)
  if rest ~= "" then
    out:insert(pandoc.Str(rest))
  end
  for i = 2, #inlines do
    out:insert(inlines[i])
  end
  while is_space(out[1]) do
    out:remove(1)
  end
  return kind, out
end

local function trim(inlines)
  while is_space(inlines[1]) do
    inlines:remove(1)
  end
  while is_space(inlines[#inlines]) do
    inlines:remove(#inlines)
  end
  return inlines
end

-- Split a paragraph at every single line break.
local function split_lines(inlines)
  local lines, cur = {}, pandoc.Inlines({})
  for _, el in ipairs(inlines) do
    if el.t == "SoftBreak" then
      table.insert(lines, cur)
      cur = pandoc.Inlines({})
    else
      cur:insert(el)
    end
  end
  table.insert(lines, cur)
  return lines
end

-- <br> written in a chapter is raw HTML, which is not valid XHTML in an EPUB: make it a line break
function RawInline(el)
  if el.format:match("html") and el.text:match("^<%s*[bB][rR]%s*/?%s*>$") then
    return pandoc.LineBreak()
  end
end

local function block_div(kind, blocks)
  return pandoc.Div(blocks, pandoc.Attr("", { "orv_" .. kind }))
end

function Para(para)
  local out = pandoc.Blocks({})
  for _, line in ipairs(split_lines(para.content)) do
    line = trim(line)
    if #line > 0 then
      local kind, rest = strip_marker(line)
      if kind then
        if #rest > 0 then
          out:insert(block_div(kind, { pandoc.Para(rest) }))
        end
      else
        out:insert(pandoc.Para(line))
      end
    end
  end
  if #out == 1 and out[1].t == "Para" then
    return out[1]
  end
  return out
end

function Div(div)
  local kind
  for _, cls in ipairs(div.classes) do
    if BLOCKS[cls] then
      kind = cls
      break
    end
  end
  if not kind then
    return nil
  end
  local classes = pandoc.List({ "orv_" .. kind })
  for _, cls in ipairs(div.classes) do
    if cls ~= kind then
      classes:insert(cls)
    end
  end
  div.classes = classes

  if kind == "window" then
    local first = div.content[1]
    if first and first.t == "Para" then
      local text = pandoc.utils.stringify(first)
      if text:match("^%[.*%]$") then
        div.content[1] = pandoc.Div({ first }, pandoc.Attr("", { "orv_window_title" }))
      end
    end
  end
  return div
end

return {
  { RawInline = RawInline },
  { Para = Para },
  { Div = Div },
}
