import XCTest
@testable import App

final class TrialPolicyTests: XCTestCase {
    private let day: Double = 24 * 60 * 60 * 1000
    private let start: Int64 = 1_800_000_000_000
    private func at(_ days: Double, purchased: Bool = false) -> TrialPolicy.Phase {
        TrialPolicy.phase(purchased: purchased, firstOpenMs: start, nowMs: start + Int64(days * day))
    }

    func testFirstTwoDaysAreQuiet() {
        XCTAssertEqual(at(0), .quiet)
        XCTAssertEqual(at(1.99), .quiet)
    }

    func testThirdDayReminds() {
        XCTAssertEqual(at(2), .reminder(trialDaysLeft: 1))
        XCTAssertEqual(at(2.9), .reminder(trialDaysLeft: 1))
    }

    func testLocksFromFourthDayWithoutGrace() {
        XCTAssertEqual(at(3), .locked)
        XCTAssertEqual(at(400), .locked)
    }

    func testDaysLeftCountsDown() {
        func left(_ d: Double) -> Int { TrialPolicy.daysLeft(firstOpenMs: start, nowMs: start + Int64(d * day)) }
        XCTAssertEqual(left(0), 3)
        XCTAssertEqual(left(1.5), 2)
        XCTAssertEqual(left(2.5), 1)
        XCTAssertEqual(left(3), 0)
        XCTAssertEqual(left(50), 0)
    }

    @MainActor func testTrialProducts() {
        XCTAssertTrue(Shop.isTrial("eu_concerts_3_day_trial"))
        XCTAssertTrue(Shop.isTrial("eu_concerts_trial_14_days"))
        XCTAssertFalse(Shop.isTrial(Shop.unlockID))
    }

    func testPurchaseUnlocksAlways() {
        XCTAssertEqual(at(3, purchased: true), .unlocked)
        XCTAssertEqual(at(100, purchased: true), .unlocked)
    }

    func testClockBeforeFirstOpenCountsAsDayZero() {
        XCTAssertEqual(at(-5), .quiet)
    }

    func testStoreNeverGoesBackAndAdoptsEarlierStart() {
        let defaults = UserDefaults(suiteName: "test-\(UUID().uuidString)")!
        let store = TrialStore(defaults: defaults, useKeychain: false)
        let first = store.firstOpen()
        XCTAssertEqual(store.firstOpen(), first)
        store.adoptStart(first - Int64(2 * day))
        XCTAssertEqual(store.firstOpen(), first - Int64(2 * day))
        store.adoptStart(first)  // senare start ignoreras
        XCTAssertEqual(store.firstOpen(), first - Int64(2 * day))
        XCTAssertEqual(store.phase(), .reminder(trialDaysLeft: 1))
    }
}

final class DataTests: XCTestCase {
    func testDayParsingAndOrder() {
        XCTAssertEqual(Day(iso: "2026-12-24"), Day(y: 2026, m: 12, d: 24))
        XCTAssertNil(Day(iso: "2026-13-01"))
        XCTAssertNil(Day(iso: "x"))
        XCTAssertLessThan(Day(y: 2026, m: 12, d: 31), Day(y: 2027, m: 1, d: 1))
        XCTAssertEqual(Day(y: 2026, m: 12, d: 31).adding(days: 1), Day(y: 2027, m: 1, d: 1))
    }

    func testTimeInHouseZone() {
        let london = TimeZone(identifier: "Europe/London")!
        let d = Day(y: 2027, m: 1, d: 15).date(at: "19:30", in: london)!
        XCTAssertEqual(d.timeIntervalSince1970, 1_800_041_400)
        XCTAssertNil(Day(y: 2027, m: 1, d: 15).date(at: "", in: london))
    }

    func testPickLang() {
        let m = ["en": "The Marriage of Figaro", "sv": "Figaros bröllop"]
        XCTAssertEqual(pickLang(m, "sv"), "Figaros bröllop")
        XCTAssertEqual(pickLang(m, "da"), "Figaros bröllop")
        XCTAssertEqual(pickLang(m, "de"), "The Marriage of Figaro")
        XCTAssertNil(pickLang([:], "sv"))
    }

    func testTranslit() {
        XCTAssertEqual(toLatin("Щелкунчик", lang: "sv"), "Sjtjelkuntjik")
        XCTAssertEqual(toLatin("Щелкунчик", lang: "en"), "Shchelkunchik")
        XCTAssertEqual(latinIfNeeded("Щелкунчик", "ru"), "Щелкунчик")
        XCTAssertEqual("Göteborg København Łódź".folded, "goteborg kobenhavn lodz")
    }

    func testParse() throws {
        let json = """
        {"generated":"2026-12-01T03:00:00+00:00","genres":["Orkester"],
         "houses":[{"id":"h","name":"Hall","city":"Wien","country":"AT","tz":"Europe/Vienna","count":2,"names":{"en":"The Hall"}}],
         "performances":[
          {"id":"a","house":"h","title":"A","date":"2026-12-02","time":"19:30","genre":"Orkester"},
          {"id":"a","house":"h","title":"dubblett","date":"2026-12-02"},
          {"id":"b","house":"h","title":"B","date":"felaktigt"}]}
        """
        let s = try Schedule.parse(Data(json.utf8))
        XCTAssertEqual(s.performances.count, 1)
        XCTAssertEqual(s.houseById["h"]?.name(for: "en"), "The Hall")
        XCTAssertEqual(s.houseById["h"]?.zone.identifier, "Europe/Vienna")
        XCTAssertEqual(s.performances[0].genre, "Orkester")
    }

    func testFilter() throws {
        let json = """
        {"generated":"g","genres":[],"houses":[{"id":"h","name":"Hall","city":"Wien","country":"AT","count":2}],
         "performances":[
          {"id":"a","house":"h","title":"Brahms","date":"2099-01-01","genre":"Orkester"},
          {"id":"b","house":"h","title":"Bach","date":"2099-01-02","genre":"Kammarmusik"},
          {"id":"c","house":"h","title":"Gammal","date":"2000-01-01","genre":"Orkester"}]}
        """
        let s = try Schedule.parse(Data(json.utf8))
        let idx = SearchIndex(s)
        var f = FilterInput(houses: [], genres: [], query: "", city: "", start: nil)
        XCTAssertEqual(idx.filter(s, f).flatMap(\.items).map(\.id), ["a", "b"])
        f.query = "bach"
        XCTAssertEqual(idx.filter(s, f).flatMap(\.items).map(\.id), ["b"])
        f.query = ""
        f.genres = ["Orkester"]
        XCTAssertEqual(idx.filter(s, f).flatMap(\.items).map(\.id), ["a"])
        f.genres = []
        f.city = "wien"
        XCTAssertEqual(idx.filter(s, f).count, 2)
        f.city = "Paris"
        XCTAssertTrue(idx.filter(s, f).isEmpty)
    }
}
