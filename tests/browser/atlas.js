// In Playwright CLI, open the local website's /atlas.html, then run-code this file.
// This test uses a fresh browser context and closes it without touching the caller's tab.
async page => {
  const assert = (condition, message) => {
    if (!condition) throw new Error(message)
  }
  const origin = new URL(page.url())
  assert(['127.0.0.1', 'localhost', '[::1]'].includes(origin.hostname), 'Open the locally served /atlas.html first.')
  const browser = page.context().browser()
  assert(browser, 'A Playwright browser context is required.')
  const context = await browser.newContext({ viewport: { width: 390, height: 844 } })
  try {
    const atlas = await context.newPage()
    const errors = []
    atlas.on('pageerror', error => errors.push(error.message))
    await atlas.goto(new URL('atlas.html', origin).href)
    const modal = atlas.getByRole('dialog')
    const button = (name, root = atlas) => root.getByRole('button', { name, exact: true })
    const details = atlas.locator('#details')
    const nameA = 'Aster'
    const nameB = 'Birch'
    const nameC = 'Cedar'
    const camp = 'infinity_expedition:camp_kit'
    const metals = 'infinity_expedition:conductors'
    const workshop = 'infinity_expedition:workshop'
    const lootr = 'infinity_expedition_frontier:lootr_claim_1'

    async function openLoad() {
      await button('Load progress').click()
      await modal.getByRole('heading', { name: 'Load progress' }).waitFor()
    }

    async function importPlayer(name, milestones, claims) {
      await openLoad()
      await modal.getByLabel('Journal name').fill(name)
      const snapshot = { DataVersion: 5000 }
      for (const milestone of milestones) snapshot[milestone] = { done: true }
      snapshot['minecraft:story/root'] = { done: true }
      snapshot['infinity_expedition:local_power'] = { done: false }
      await modal.getByLabel('Advancements file').setInputFiles({
        name: 'player.json',
        mimeType: 'application/json',
        buffer: Buffer.from(JSON.stringify(snapshot)),
      })
      if (claims !== undefined) await submit('player.json', claims)
      else await button('Load file', modal).click()
      await modal.waitFor({ state: 'hidden' })
    }

    async function selectPlayer(name) {
      await openLoad()
      await modal.getByRole('button', { name: new RegExp('^' + name + ' ') }).click()
      await modal.waitFor({ state: 'hidden' })
    }

    async function selectShelter() {
      await atlas.getByRole('button', { name: /^First shelter,/ }).click()
      await details.getByRole('heading', { name: 'First shelter' }).waitFor()
    }

    async function expectJournalFlags({ pinned = false, checked = false, complete = false } = {}) {
      assert(await details.locator('#pin').getAttribute('aria-pressed') === String(pinned), 'Wrong pin state')
      assert(await details.locator('[data-step="0"]').isChecked() === checked, 'Wrong checklist state')
      assert(await details.getByText('Marked complete', { exact: true }).isVisible() === complete, 'Wrong manual completion state')
    }

    async function chooseCompared(letter, name) {
      const select = modal.getByRole('combobox', { name: 'Player ' + letter, exact: true })
      await select.selectOption({ label: name })
      return select
    }

    async function openCompare() {
      await openLoad()
      await button('Compare progress', modal).click()
      await modal.getByRole('heading', { name: 'Compare progress' }).waitFor()
    }

    async function group(name, count) {
      const tab = modal.getByRole('button', { name: new RegExp('^' + count + '\\s*' + name + '$') })
      await tab.focus()
      await tab.press('Enter')
      assert(await tab.getAttribute('aria-pressed') === 'true', name + ' did not become selected')
      assert(await tab.evaluate(element => document.activeElement === element), name + ' lost keyboard focus')
      assert((await modal.getByRole('status').innerText()).includes(count + (count === 1 ? ' milestone' : ' milestones')), 'Missing accessible ' + name + ' summary')
    }

    const rows = () => modal.locator('#comparison .questRow')
    const ownership = (title, ownerA, ownerB) => modal.getByRole('button', {
      name: new RegExp(title + '.*Player A ' + ownerA + '.*Player B ' + ownerB),
    })

    await openLoad()
    assert(await modal.locator('[data-profile]').count() === 1, 'Clean site should have only Personal journal')
    assert(await button('Compare progress', modal).count() === 0, 'Compare opened without saved snapshots')
    await atlas.keyboard.press('Escape')

    await importPlayer(nameA, [camp, lootr])
    await selectShelter()
    await button('Pin quest', details).click()
    await details.locator('[data-step="0"]').check()
    await button('Mark complete', details).click()
    await expectJournalFlags({ pinned: true, checked: true, complete: true })

    await openLoad()
    assert(await button('Compare progress', modal).count() === 0, 'Compare opened with one snapshot')
    await atlas.keyboard.press('Escape')
    await importPlayer(nameB, [metals, lootr])
    await selectShelter()
    await expectJournalFlags()
    await importPlayer(nameC, [workshop])
    await selectShelter()
    await expectJournalFlags()

    await openCompare()
    await chooseCompared('A', nameA)
    const right = await chooseCompared('B', nameB)
    assert(await rows().count() === 2, 'Expected two exclusive milestones')
    await ownership('Camp kit', 'earned', 'missing').waitFor()
    await ownership('Conductors', 'missing', 'earned').waitFor()
    assert((await modal.locator('#leftPlayerScore').innerText()).includes('5 XP'), 'Wrong Aster milestone XP')
    assert((await modal.locator('#rightPlayerScore').innerText()).includes('8 XP'), 'Wrong Birch milestone XP')
    assert(await modal.locator('#content').evaluate(el => el.clientWidth === el.scrollWidth), 'Mobile dialog overflows')

    await group('Both', 1)
    assert(await rows().count() === 1 && await rows().first().locator('.earned').count() === 2, 'Expected shared Lootr milestone')
    await group('Neither', 33)
    assert(await rows().count() === 33, 'Expected 33 unearned milestones')
    await right.selectOption({ label: nameA })
    await modal.locator('#comparison').getByText('Choose two different saves.').waitFor()
    assert(await rows().count() === 0, 'Same-snapshot selection still shows results')
    assert(await modal.locator('#leftPlayerLabel').innerText() === nameA, 'Picking the same snapshot unexpectedly changed Player A')
    await chooseCompared('B', nameC)
    await group('One player', 3)
    await ownership('Workshop fittings', 'missing', 'earned').waitFor()
    await button('Back to saved players', modal).click()
    await modal.getByRole('heading', { name: 'Load progress' }).waitFor()
    assert((await modal.locator('[aria-current="true"]').innerText()).includes(nameC), 'Comparing changed the active journal')
    await atlas.keyboard.press('Escape')

    await selectPlayer(nameA)
    await selectShelter()
    await expectJournalFlags({ pinned: true, checked: true, complete: true })
    await atlas.reload()
    await details.getByRole('heading', { name: 'First shelter' }).waitFor()
    await expectJournalFlags({ pinned: true, checked: true, complete: true })
    await openLoad()
    assert(await modal.locator('[data-profile]').count() === 4, 'Reload did not retain all three snapshots')
    await atlas.keyboard.press('Escape')

    await importPlayer(nameA, [metals, lootr])
    await selectShelter()
    await expectJournalFlags({ pinned: true, checked: true, complete: true })
    await openLoad()
    assert(await modal.locator('[data-profile]').count() === 4, 'Reimport duplicated the same-named journal')
    assert((await modal.locator('[aria-current="true"]').innerText()).includes(nameA), 'Reimport did not select the updated journal')
    await button('Compare progress', modal).click()
    await chooseCompared('A', nameA)
    await chooseCompared('B', nameB)
    assert(await rows().count() === 0, 'Same-name update retained stale progress')
    await modal.getByText('Both saves have the same milestones.').waitFor()
    await group('Both', 2)
    await ownership('Conductors', 'earned', 'earned').waitFor()
    assert(errors.length === 0, 'Browser errors: ' + errors.join('; '))

    await atlas.keyboard.press('Escape')
    await openLoad()
    await modal.getByRole('button', { name: /Personal journal/ }).click()
    await modal.waitFor({ state: 'hidden' })
    for (const title of ['Camp kit', 'Conductors', 'Dark archive', 'Engineering stock', 'First shelter', 'Fission plant']) {
      await atlas.keyboard.press('/')
      await atlas.getByRole('searchbox').fill(title)
      await atlas.getByRole('searchbox').press('Enter')
      if (await modal.isVisible()) throw Error('Search remained open for ' + title + ' ' + await modal.innerText())
      await details.getByRole('heading', { name: title }).waitFor()
      await button('Pin quest').click()
    }
    async function packing() {
      await button('Journal').click()
      await button('Packing list').click()
    }
    await packing()
    const fields = atlas.locator('#journal input[data-material]')
    assert(await fields.count() === 9, 'Wrong count of distinct inventory requirements')
    assert(await atlas.locator('[data-material="minecraft:echo_shard"]').count() === 1, 'Shared item listed twice')
    for (const i of [0, 2, 7]) await fields.nth(i).check()
    for (const [width, height] of [[1440, 900], [390, 844], [320, 620], [1030, 720]]) {
      await atlas.setViewportSize({ width, height })
      assert(await atlas.locator('#journal').evaluate(el => el.scrollWidth === el.clientWidth), 'Layout at ' + width)
    }
    await atlas.reload()
    await packing()
    const count = () => atlas.locator('#packedCount').innerText()
    assert((await count()) === '3 of 9 packed', 'Packing checks lost after reload')
    await button('Camp kit', atlas.locator('#journal')).first().click()
    await button('Mark complete').click()
    await packing()
    assert(await fields.count() === 6, 'Completed quest still visible in packing list')
    await button('Uncheck all').click()
    assert((await count()) === '0 of 6 packed', 'Failed to clear visible checks')
    await button('Complete').click()
    assert(await atlas.locator('#journal .questRow').count() === 1, 'Packing checks marked quests complete')
    await atlas.locator('#journal .questRow').first().click()
    await button('Undo completion').click()
    await packing()
    assert((await count()) === '2 of 9 packed', 'Hidden checks lost on undo')
    await selectPlayer(nameA)
    await packing()
    assert(await fields.count() === 0, 'Packing list leaked between profiles')
    assert(errors.length === 0, 'Browser errors in packing list')
    await button('Map').click()
    for (const title of ['Conductors', 'Workshop fittings', 'Furnace upgrade', 'Field relay', 'Frequency route', 'Quartz survey']) {
      await atlas.keyboard.press('/')
      await atlas.getByRole('searchbox').fill(title)
      await atlas.getByRole('searchbox').press('Enter')
      assert(await details.locator('h2').innerText() === title, 'Search sent the player to the wrong quest')
      const guide = details.locator('details').last()
      await guide.locator('summary').click()
      assert(await guide.locator('li').count() >= 2, 'Missing route details for ' + title)
    }
    for (const query of ['Oak Drawer', 'Oak Kitchen Drawer', 'ME Pattern Provider', '1k ME Item Storage Cell', '16k ME Item Storage Cell']) {
      await atlas.keyboard.press('/')
      await atlas.getByRole('searchbox').fill(query)
      assert(await atlas.locator('#results .questRow').count() >= 1, 'No item search result for ' + query)
      await atlas.getByRole('searchbox').press('Enter')
    }
    for (const [terms, spirit] of [['Foliot Janitor', 'janitor'], ['foliot crusher', 'crusher'],
                                   ['co-op summoner', 'crusher'], ['double raw copper', 'crusher'], ['Mekanism  gold dust', 'crusher']]) {
      await atlas.keyboard.press('/')
      await atlas.getByRole('searchbox').fill(terms)
      await atlas.getByRole('searchbox').press('Enter')
      assert(await details.locator('h2').innerText() === 'Arcane network', 'Missing ritual for ' + terms)
      const entry = details.locator('#foliot-' + spirit)
      await entry.focus()
      await atlas.keyboard.press('Enter')
      assert(await modal.locator('[data-summon="' + spirit + '"]').getAttribute('aria-pressed') === 'true', 'Wrong spirit')
      assert(await modal.locator('[data-phase="0"]').getAttribute('aria-pressed') === 'true', 'Skipped preparation')
      if (terms === 'co-op summoner') {
        await modal.locator('#riteTeam summary').click()
        await modal.locator('[data-duty="builder"]').click()
        await modal.locator('[data-phase="2"]').click()
        await modal.locator('[data-book="sacrificial_bowl"]').first().click()
        await modal.getByRole('button', {name: /Foliot Crusher/}).first().click()
        const task = modal.locator('#riteTask')
        assert(await task.isVisible() && (await task.innerText()).includes('Silver Ingot'), 'Lost builder after recipe')
        await modal.locator('[data-duty="summoner"]').click()
        assert(/empty hand.*put it back/.test(await task.innerText()), 'Missing offering recovery')
      }
      await atlas.keyboard.press('Escape')
      assert(await entry.evaluate(el => document.activeElement === el), 'Lost ritual focus on close')
    }
    assert(errors.length === 0, 'Browser errors in walkthroughs')

    const groups = await atlas.locator('#catalog').evaluate(el =>
      JSON.parse(el.textContent).flatMap(c => c.nodes).filter(node => node.recipes))
    const allRecipes = new Set()
    for (const quest of groups) {
      await atlas.keyboard.press('/')
      await atlas.getByRole('searchbox').fill(quest.title)
      await atlas.getByRole('searchbox').press('Enter')
      await details.locator('#recipes').click()
      const choices = modal.locator('[data-recipe]')
      assert(await choices.count() === quest.recipes.length, 'Recipe count ' + quest.title)
      for (const [i, recipe] of quest.recipes.entries()) {
        await choices.nth(i).click()
        allRecipes.add(recipe.result)
        const card = modal.locator('#recipeCard')
        assert(await card.locator('h3:first-child').innerText() === recipe.title, 'Wrong recipe ' + recipe.title)
        const anyOrder = (await card.locator('.recipeSource').innerText()).includes('Any order')
        assert(anyOrder === Boolean(recipe.shapeless), 'Shapeless label ' + recipe.title)
        assert(await card.locator('.craftResult').getAttribute('title') === recipe.result, 'Wrong result')
        assert(await card.locator('.craftResult b').innerText() === '× ' + recipe.yield, 'Wrong yield')
        const grid = await card.locator('.craftGrid span').evaluateAll(cells =>
          cells.map(c => c.getAttribute('data-cell')))
        assert(JSON.stringify(grid) === JSON.stringify(recipe.grid), 'Wrong layout ' + recipe.title)
        const ingredient = card.locator('[data-ingredient]').first()
        const id = await ingredient.getAttribute('data-ingredient')
        await ingredient.focus()
        await atlas.keyboard.press('Enter')
        const matches = recipe.grid.filter(key => key === id).length
        assert(await card.locator('.highlight').count() === matches, 'Highlight ' + recipe.title)
        await ingredient.click()
        assert(await card.locator('.highlight').count() === 0, 'Clear selection')
        assert(!await modal.evaluate(el => el.scrollWidth > el.clientWidth), 'Recipe overflow')
      }
      await atlas.keyboard.press('Escape')
      await modal.waitFor({ state: 'hidden' })
    }
    assert(groups.length === 18 && allRecipes.size === 56, 'Expected 56 recipes in 18 quest groups')
    await atlas.keyboard.press('/')
    await atlas.getByRole('searchbox').fill('Pattern workshop')
    await atlas.getByRole('searchbox').press('Enter')
    await details.locator('#recipes').click()
    const recipeTitle = modal.locator('#recipeCard h3').first()
    for (const [item, title] of [['crafting_terminal', 'ME Crafting Terminal'], ['terminal', 'ME Terminal']]) {
      await modal.locator('[data-ingredient="ae2:' + item + '"]').click()
      const follow = modal.locator('#ingredientRecipe button')
      await follow.focus()
      await atlas.keyboard.press('Enter')
      assert(await recipeTitle.innerText() === title, 'Ingredient recipe ' + title)
      assert(!await modal.evaluate(el => el.scrollWidth > el.clientWidth), 'Nested recipe overflow')
    }
    for (const title of ['ME Crafting Terminal', 'ME Pattern Encoding Terminal']) {
      await modal.locator('#recipeBack').click()
      assert(await recipeTitle.innerText() === title, 'Recipe history ' + title)
    }
    await atlas.keyboard.press('Escape')
    assert(await details.locator('h2').innerText() === 'Pattern workshop', 'Recipe links changed the quest')
    await atlas.keyboard.press('/')
    await atlas.getByRole('searchbox').fill('functionalstorage:linking_tool')
    await atlas.getByRole('searchbox').press('Enter')
    assert(await details.locator('h2').innerText() === 'Bulk workshop', 'Search by recipe')
    assert(errors.length === 0, 'Browser errors in recipes')

    const tiers = [1, 10, 25, 50, 100].map(n => 'infinity_expedition_frontier:lootr_claim_' + n)
    const meter = details.locator('#trailMeter')
    const submit = async (filename, value) => {
      await modal.locator('#statsFile').setInputFiles({
        name: filename,
        mimeType: 'application/json',
        buffer: Buffer.from(JSON.stringify({ DataVersion: 5000, stats: { 'minecraft:custom': { 'lootr:looted': value } } })),
      })
      await button('Load file', modal).click()
    }
    await importPlayer('Private trail', tiers.slice(0, 3), 49)
    await atlas.goto(new URL('atlas.html#quest/lootr_claim_50', origin).href)
    await details.getByRole('heading', { name: '50 claims', exact: true }).waitFor()
    const expectText = async text => assert((await meter.innerText()).includes(text), 'Missing counter text ' + text)
    await expectText('1 more to reach 50 claims')
    assert(await meter.locator('.earned').count() === 3, 'Only completed advancements count as awards')
    // Saved journals load artwork from a separate base directory.
    const journalPage = new URL(atlas.url())
    await atlas.evaluate(() => {
      const base = document.createElement('base')
      base.href = new URL('./', location.href).href
      document.head.prepend(base)
    })
    await button('100 claims, unearned', meter).click()
    journalPage.hash = 'quest/lootr_claim_100'
    assert(atlas.url() === journalPage.href, 'Quest selection replaced the journal path with its asset folder')
    await button('Share quest', details).click()
    const shared = await modal.locator('#questLink').inputValue()
    assert(shared === 'https://allenplay7.github.io/horizon-infinity/atlas.html#quest/lootr_claim_100', 'Share only the public quest URL')
    await atlas.keyboard.press('Escape')
    await atlas.reload()
    await expectText('49 Lootr claims')
    assert(await details.locator('h2').innerText() === '100 claims', 'Shared target on page load')
    await openLoad()
    await modal.getByLabel('Journal name').fill('Private trail')
    await modal.getByLabel('Advancements file').setInputFiles({
      name: 'player.json', mimeType: 'application/json', buffer: Buffer.from('{"DataVersion":5000}'),
    })
    await submit('other.json', 50)
    await modal.getByText(/matching filenames/).waitFor()
    await submit('player.json', -1)
    await modal.getByText(/Invalid Lootr claim count/).waitFor()
    await atlas.keyboard.press('Escape')
    await expectText('49 Lootr claims')
    await importPlayer('Private trail', tiers.slice(0, 3), 100)
    await expectText('Stats and awards differ')
    assert(await meter.locator('.earned').count() === 3, 'Inconsistent stats granted progress')
    await importPlayer('Private trail', tiers, 101)
    await expectText('101 Lootr claims')
    await expectText('All five milestones earned')
    await importPlayer('Private trail', tiers.slice(0, 2))
    await expectText('2 / 5 awards')
    assert(!(await meter.innerText()).includes('101 Lootr claims'), 'Stale stats after refreshing without counter')
    await importPlayer('Private trail', [], 0)
    await expectText('1 more to reach 1 claim')
    await importPlayer('Private trail', [lootr], 1)
    await openCompare()
    await chooseCompared('A', 'Private trail')
    await chooseCompared('B', nameB)
    assert(await modal.locator('#leftPlayerScore .playerClaims').innerText() === '1 Lootr claim', 'Compare personal claims')
    assert(await modal.locator('#rightPlayerScore .playerClaims').count() === 0, 'Claim count leaked between players')
    assert(errors.length === 0, 'Browser errors in Treasure trail')
    return 'Verified comparisons, journals, refresh, packing list, recipe links, crafting grids, Treasure stats and private quest links.'
  } finally {
    await context.close()
  }
}
