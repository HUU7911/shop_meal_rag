import { test } from 'node:test'
import assert from 'node:assert/strict'
import { normalizeSpokenPrices as n } from '../src/lib/speechText.ts'

test('spoken prices become digits', () => {
    for (const [spoken, expected] of [
        ['món cơm dưới năm mươi nghìn', 'món cơm dưới 50 nghìn'],
        ['tầm ba lăm ngàn thôi', 'tầm 35 ngàn thôi'],
        ['hăm lăm nghìn', '25 nghìn'],
        ['Một trăm hai mươi nghìn?', '120 nghìn?'],
        ['từ hai mươi đến năm mươi nghìn', 'từ 20 đến 50 nghìn'],
        ['dưới năm chục', 'dưới 50'],
        ['một triệu', '1 triệu'],
        ['dưới 50.000 đồng', 'dưới 50.000 đồng'],
    ]) assert.equal(n(spoken), expected)
})

test('dish names and unclear numbers stay unchanged', () => {
    for (const text of ['cơm ba chỉ', 'chè ba màu', 'cho mình hai phần', 'trăm hai nghìn', 'năm nay có món gì']) {
        assert.equal(n(text), text)
    }
})