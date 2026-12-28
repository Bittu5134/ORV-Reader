--[[
ORV custom Markdown -> structured HTML (web) / XHTML (EPUB).

Single-line shorthand (a paragraph that starts with the prefix):
  !! text   system message           @@ text   constellation true voice
  %% text   outer god speech         ?? text   translator / editor notice
  > text    quote (native blockquote)

Multi-line blocks (one styled line per source line):
  ::: system | constellation | outergod | quote | notice
  line one
  line two
  :::

System windows:
  ::: window            optional variants: ::: {.window .scenario} / .status / .item / .message
  # [Title]             -> title bar
  Key: Value            -> aligned key/value row
                        (blank line, then `---`, then blank line -> divider)
  any other line        -> body line
  :::

Used by scripts/build_web.py and scripts/build_epub.py, so both outputs match.
]]

local BLOCK_KINDS = {
  system = true, constellation = true, outergod = true, quote = true, notice = true,
}
local PREFIXES = { ["!!"] = "system", ["@@"] = "constellation", ["%%"] = "outergod", ["??"] = "notice" }
local WINDOW_VARIANTS = { scenario = true, status = true, item = true, message = true, skill = true }

-- Split a list of inlines on (soft / hard) line breaks.
local function split_lines(inlines)
  local lines, cur = {}, pandoc.Inlines{}
  for _, el in ipairs(inlines) do
    if el.t == "SoftBreak" or el.t == "LineBreak" then
      if #cur > 0 then lines[#lines + 1] = cur end
      cur = pandoc.Inlines{}
    else
      cur:insert(el)
    end
  end
  if #cur > 0 then lines[#lines + 1] = cur end
  return lines
end

-- Every paragraph inside a block becomes one paragraph per source line.
local function explode_lines(blocks)
  local out = pandoc.Blocks{}
  for _, b in ipairs(blocks) do
    if b.t == "Para" or b.t == "Plain" then
      for _, line in ipairs(split_lines(b.content)) do
        out:insert(pandoc.Para(line))
      end
    elseif b.t == "BlockQuote" or (b.t == "Div" and #b.classes == 0) then
      out:extend(explode_lines(b.content))
    else
      out:insert(b)
    end
  end
  return out
end

local function kind_block(kind, blocks)
  return pandoc.Div(explode_lines(blocks), pandoc.Attr("", { "orv-" .. kind }))
end

-- "Key: Value" detection on one window line. Returns key inlines, value inlines or nil.
local function split_key_value(line)
  local words = 0
  for i, el in ipairs(line) do
    if el.t == "Space" then
      words = words + 1
      if words > 5 then return nil end
    elseif el.t == "Str" then
      local text = el.text
      if text:sub(-1) == ":" and #text > 1 then
        local nxt = line[i + 1]
        if nxt == nil or nxt.t == "Space" then
          local key = pandoc.Inlines{}
          for j = 1, i - 1 do key:insert(line[j]) end
          key:insert(pandoc.Str(text:sub(1, -2)))
          local value = pandoc.Inlines{}
          for j = i + 2, #line do value:insert(line[j]) end
          local key_text = pandoc.utils.stringify(key)
          if #key_text > 40 or key_text:match("^[\"'“‘「]") then return nil end
          return key, value
        end
      end
    elseif el.t ~= "Emph" and el.t ~= "Strong" and el.t ~= "Span" and el.t ~= "Quoted" then
      return nil
    end
  end
  return nil
end

local function window_line(line)
  local key, value = split_key_value(line)
  if key then
    return pandoc.Div({ pandoc.Plain({
      pandoc.Span(key, pandoc.Attr("", { "orv-key" })),
      pandoc.Span(value, pandoc.Attr("", { "orv-val" })),
    }) }, pandoc.Attr("", { "orv-row" }))
  end
  return pandoc.Div({ pandoc.Plain(line) }, pandoc.Attr("", { "orv-line" }))
end

local function build_window(div)
  local classes = { "orv-window" }
  for _, c in ipairs(div.classes) do
    if WINDOW_VARIANTS[c] then classes[#classes + 1] = "orv-window-" .. c end
  end

  local title, body = nil, pandoc.Blocks{}
  for idx, b in ipairs(div.content) do
    if b.t == "Header" and idx == 1 and title == nil then
      title = pandoc.Div({ pandoc.Plain(b.content) }, pandoc.Attr("", { "orv-window-title" }))
    elseif b.t == "Header" then
      body:insert(pandoc.Div({ pandoc.Plain(b.content) }, pandoc.Attr("", { "orv-window-heading" })))
    elseif b.t == "HorizontalRule" then
      body:insert(pandoc.Div({}, pandoc.Attr("", { "orv-divider" })))
    elseif b.t == "Para" or b.t == "Plain" then
      for _, line in ipairs(split_lines(b.content)) do
        body:insert(window_line(line))
      end
    else
      body:insert(b)
    end
  end

  local content = pandoc.Blocks{}
  if title then content:insert(title) end
  content:insert(pandoc.Div(body, pandoc.Attr("", { "orv-window-body" })))
  return pandoc.Div(content, pandoc.Attr(div.identifier, classes))
end

local function prefixed(block)
  local c = block.content
  if #c >= 2 and c[1].t == "Str" and PREFIXES[c[1].text] and c[2].t == "Space" then
    local kind = PREFIXES[c[1].text]
    local rest = pandoc.Inlines{}
    for i = 3, #c do rest:insert(c[i]) end
    return kind_block(kind, { pandoc.Para(rest) })
  end
  return nil
end

return {
  {
    Div = function(div)
      if div.classes:includes("window") then
        return build_window(div)
      end
      for _, c in ipairs(div.classes) do
        if BLOCK_KINDS[c] then return kind_block(c, div.content) end
      end
    end,
    BlockQuote = function(bq) return kind_block("quote", bq.content) end,
    Para = prefixed,
    Plain = prefixed,
  },
}
