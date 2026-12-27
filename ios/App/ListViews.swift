import SwiftUI

struct PerformanceList: View {
    @Environment(AppModel.self) private var model
    let schedule: Schedule
    let onOpen: (Performance, Bool) -> Void
    let addToCalendar: (Performance) -> Void

    var body: some View {
        ScrollViewReader { proxy in
            List {
                if model.near != nil && !model.groups.isEmpty {
                    Text(L("within_km", P("n_performances", model.visibleCount), Int(nearKm)))
                        .font(.caption).foregroundStyle(Color.appDim)
                        .listRowSeparator(.hidden).listRowBackground(Color.clear)
                }
                if model.groups.isEmpty && !model.filtering {
                    VStack(spacing: 8) {
                        Text(L("nothing_matches")).font(.body)
                        if model.hasFilters { Button(L("show_all")) { model.clearFilters() } }
                    }
                    .frame(maxWidth: .infinity)
                    .padding(32)
                    .listRowSeparator(.hidden)
                    .listRowBackground(Color.clear)
                }
                ForEach(model.groups) { g in
                    Section {
                        ForEach(g.items) { p in
                            PerformanceCard(p: p, house: schedule.houseById[p.houseId],
                                            text: model.texts[p.url] ?? model.texts[p.url(for: appLang)],
                                            onOpen: { onOpen(p, $0) }, onCalendar: { addToCalendar(p) },
                                            distance: model.distance(p))
                                .id(p.id)
                                .listRowInsets(EdgeInsets(top: 4, leading: 12, bottom: 4, trailing: 12))
                                .listRowSeparator(.hidden)
                                .listRowBackground(Color.clear)
                        }
                    } header: {
                        DayHeader(day: g.day)
                    }
                }
                Footer(schedule: schedule)
                    .listRowSeparator(.hidden)
                    .listRowBackground(Color.clear)
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .scrollDismissesKeyboard(.immediately)
            .refreshable { await model.refresh() }
            .onChange(of: model.resultVersion) {
                if let first = model.groups.first?.items.first?.id { proxy.scrollTo(first, anchor: .top) }
            }
        }
    }
}

/// "Idag", "Imorgon" eller "Lördag 20 december".
func dayText(_ day: Day) -> String {
    let today = Day.today()
    if day == today { return L("today") }
    if day == today.adding(days: 1) { return L("tomorrow") }
    return capitalizedFirst(formatDay(day, patternKey: day.y != today.y ? "fmt_day_year" : "fmt_day"))
}

struct DayHeader: View {
    let day: Day

    var body: some View {
        let today = Day.today()
        let text: String
        if day == today {
            text = L("today")
        } else if day == today.adding(days: 1) {
            text = L("tomorrow")
        } else {
            text = capitalizedFirst(formatDay(day, patternKey: day.y != today.y ? "fmt_day_year" : "fmt_day"))
        }
        return Text(text)
            .font(.subheadline.weight(.bold))
            .foregroundStyle(Color.appPrimary)
            .textCase(nil)
            .padding(.horizontal, 4)
            .padding(.top, 10)
            .padding(.bottom, 4)
            .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct PerformanceCard: View {
    let p: Performance
    let house: House?
    /// Sidans korta beskrivning, som "Läs mer" fäller ut i kortet. "Hemsida" öppnar sidan.
    let text: String?
    let onOpen: (Bool) -> Void
    let onCalendar: () -> Void
    /// Avstånd från användarens position (km), visas när Nära mig är på
    var distance: Double? = nil
    /// Datumet på kortet (i listor som inte är grupperade per dag: kartan och sparade)
    var showDate = false
    @Environment(Favorites.self) private var favorites
    @State private var expanded = false

    var body: some View {
        let cancelled = p.status == "installt"
        let title = p.title(for: appLang)
        let venue = p.venue(for: appLang)
        let info = p.url(for: appLang)
        HStack(alignment: .top, spacing: 10) {
            // Klockslaget i husets lokala tid; ligger huset i en annan tidszon än telefonen står zonen under.
            VStack(alignment: .leading, spacing: 2) {
                Text(p.time.isEmpty ? "–" : formatTime(p.time))
                    .font(.headline)
                    .foregroundStyle(Color.appPrimary)
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
                let code = house.map { zoneCode($0.tz, p.date, p.time) } ?? ""
                if !code.isEmpty {
                    Text(code).font(.caption2).foregroundStyle(Color.appDim)
                }
            }
            .frame(width: uses24h ? 52 : 72, alignment: .leading)

            VStack(alignment: .leading, spacing: 4) {
                if showDate {
                    Text(dayText(p.date)).font(.caption.weight(.semibold)).foregroundStyle(Color.appPrimary)
                }
                HStack(alignment: .top, spacing: 6) {
                    Text(title)
                        .font(.headline.weight(.regular))
                        .italic(cancelled)
                        .foregroundStyle(cancelled ? Color.appDim : Color.primary)
                        .lineLimit(2)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    let saved = favorites.contains(p)
                    Button { favorites.toggle(p, house: house) } label: {
                        Image(systemName: saved ? "star.fill" : "star")
                            .foregroundStyle(saved ? Color.appPrimary : Color.appDim)
                            .imageScale(.large)
                            .frame(minWidth: 32, minHeight: 28)
                    }
                    .buttonStyle(.borderless)
                    .accessibilityLabel(L(saved ? "unsave" : "save"))
                }
                let place = whereText(venue: venue)
                if !place.isEmpty || distance != nil {
                    HStack(spacing: 6) {
                        if !place.isEmpty { Text(place).font(.subheadline).foregroundStyle(Color.appDim) }
                        if let distance {
                            Label(distanceLabel(distance), systemImage: "location")
                                .font(.caption).foregroundStyle(Color.appDim).labelStyle(.titleAndIcon)
                                .fixedSize()
                        }
                    }
                }
                HStack(spacing: 6) {
                    Tag(text: genreLabel(p.genre), bg: .appSecondaryContainer, fg: .appOnSecondaryContainer)
                    if !p.note.isEmpty {
                        Tag(text: noteLabel(p.note), bg: .appPrimaryContainer, fg: .appOnPrimaryContainer)
                    }
                    switch p.status {
                    case "utsalt": Tag(text: L("status_sold_out"), bg: .appSurfaceVariant, fg: .appDim)
                    case "installt": Tag(text: L("status_cancelled"), bg: .appErrorContainer, fg: .appOnErrorContainer)
                    case "fa-biljetter": Tag(text: L("status_few_left"), bg: .appTertiaryContainer, fg: .appOnTertiaryContainer)
                    default: EmptyView()
                    }
                }
                if let text, expanded {
                    Text(text)
                        .font(.subheadline)
                        .foregroundStyle(Color.primary)
                        .fixedSize(horizontal: false, vertical: true)
                        .padding(.top, 4)
                }
                HStack(spacing: 14) {
                    if text != nil {
                        Button(L(expanded ? "show_less" : "read_more")) { expanded.toggle() }
                            .buttonStyle(.borderless)
                            .font(.subheadline.weight(.semibold))
                    }
                    Spacer(minLength: 0)
                    if !cancelled {
                        Button(action: onCalendar) {
                            Image(systemName: "calendar.badge.plus").font(.body)
                        }
                        .buttonStyle(.borderless)
                        .accessibilityLabel(L("add_to_calendar"))
                    }
                    if !p.ticketUrl.isEmpty && p.ticketUrl != info && !cancelled && p.status != "utsalt" {
                        Button(L("tickets")) { onOpen(true) }
                            .buttonStyle(.borderless)
                            .font(.subheadline.weight(.semibold))
                    }
                    Button(L("website")) { onOpen(false) }
                        .buttonStyle(.borderless)
                        .font(.subheadline.weight(.semibold))
                }
                .lineLimit(1)
                .minimumScaleFactor(0.75)
                .padding(.top, 2)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 12).fill(Color.appSurfaceContainer))
        .contentShape(Rectangle())
        .onTapGesture { if text != nil { expanded.toggle() } else { onOpen(false) } }
    }

    private func whereText(venue: String) -> String {
        var parts: [String] = []
        if let house { parts.append(house.nameWithCity(appLang, cityLabel: cityLabel(house.city))) }
        if !venue.isEmpty && venue != house?.name && venue != house?.name(for: appLang) { parts.append(venue) }
        if !p.city.isEmpty && p.city != house?.city && !venue.contains(p.city) { parts.append(cityLabel(p.city)) }
        return parts.joined(separator: " · ")
    }
}

struct Tag: View {
    let text: String
    let bg: Color
    let fg: Color

    var body: some View {
        Text(text)
            .font(.caption.weight(.medium))
            .lineLimit(1)
            .padding(.horizontal, 8)
            .padding(.vertical, 2)
            .background(RoundedRectangle(cornerRadius: 6).fill(bg))
            .foregroundStyle(fg)
    }
}

struct Footer: View {
    let schedule: Schedule

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(L("coverage_note")).font(.subheadline).foregroundStyle(Color.appPrimary)
            Text(L("footer", formatUpdated(schedule.generated) ?? L("unknown")))
                .font(.footnote)
                .foregroundStyle(Color.appDim)
        }
        .padding(12)
    }
}

// MARK: - Välj hus

struct HouseSheet: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @State private var expanded = Set<String>()

    private struct CountryGroup: Identifiable {
        let id: String
        let houses: [House]
    }

    var body: some View {
        // Hus utan aktuella föreställningar visas inte
        let houses = model.schedule?.houses.filter { $0.count > 0 } ?? []
        let groups = Dictionary(grouping: houses, by: \.country)
            .map { CountryGroup(id: $0.key, houses: $0.value) }
            .sorted { countryName($0.id).localizedCompare(countryName($1.id)) == .orderedAscending }
        let selected = model.selectedHouses
        NavigationStack {
            List {
                Section {
                    Text(selected.isEmpty ? L("none_selected_hint") : P("n_selected", selected.count))
                        .font(.subheadline).foregroundStyle(Color.appDim)
                    Text(L("coverage_note")).font(.subheadline).foregroundStyle(Color.appPrimary)
                }
                ForEach(groups) { g in
                    let ids = g.houses.map(\.id)
                    let n = ids.filter { selected.contains($0) }.count
                    let isOpen = expanded.contains(g.id) || (n > 0 && n < ids.count)
                    Section {
                        HStack(spacing: 10) {
                            Button { model.setHouses(ids, on: n < ids.count) } label: {
                                Image(systemName: n == 0 ? "square" : n == ids.count ? "checkmark.square.fill" : "minus.square.fill")
                                    .font(.title3)
                                    .foregroundStyle(Color.appPrimary)
                            }
                            .buttonStyle(.borderless)
                            Text(countryLabel(g.id)).font(.headline).foregroundStyle(Color.appPrimary)
                            Spacer()
                            Text("\(g.houses.reduce(0) { $0 + $1.count })").font(.subheadline).foregroundStyle(Color.appDim)
                            Image(systemName: "chevron.down")
                                .rotationEffect(.degrees(isOpen ? 180 : 0))
                                .foregroundStyle(Color.appDim)
                        }
                        .contentShape(Rectangle())
                        .onTapGesture {
                            if expanded.contains(g.id) { expanded.remove(g.id) } else { expanded.insert(g.id) }
                        }
                        if isOpen {
                            ForEach(g.houses) { h in HouseRow(house: h, checked: selected.contains(h.id)) { model.toggleHouse(h.id) } }
                        }
                    }
                }
            }
            .listStyle(.insetGrouped)
            .navigationTitle(L("choose_houses"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button(L("close")) { dismiss() } }
            }
        }
    }
}

private struct HouseRow: View {
    let house: House
    let checked: Bool
    let toggle: () -> Void

    var body: some View {
        let kind: String = {
            switch house.season {
            case "sommar", "festival": return L("season_summer")
            case "projekt": return L("season_project")
            case "distrikt": return L("season_district")
            default: return ""
            }
        }()
        HStack(spacing: 10) {
            Image(systemName: checked ? "checkmark.square.fill" : "square")
                .font(.title3)
                .foregroundStyle(Color.appPrimary)
            VStack(alignment: .leading, spacing: 2) {
                Text(house.name(for: appLang)).font(.body)
                Text([cityLabel(house.city), kind].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(.caption).foregroundStyle(Color.appDim)
            }
            Spacer()
            Text(house.count == 0 ? L("none_right_now") : "\(house.count)").font(.subheadline).foregroundStyle(Color.appDim)
        }
        .padding(.leading, 12)
        .contentShape(Rectangle())
        .onTapGesture(perform: toggle)
    }
}

// MARK: - Om appen

struct AboutSheet: View {
    @Environment(AppModel.self) private var model
    @Environment(Shop.self) private var shop
    @Environment(\.dismiss) private var dismiss
    @State private var showUnlock = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    // Bruksanvisningen (gen_strings_guide.py) överst, sedan "Om appen"
                    ForEach(1...6, id: \.self) { i in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(L("guide_h\(i)")).font(.headline)
                            Text(L("guide_t\(i)")).font(.subheadline)
                        }
                    }
                    Divider()
                    Text(L("about_title")).font(.headline)
                    Text(L("about_text"))
                    Text(L("coverage_note")).foregroundStyle(Color.appPrimary)
                    Text(L("unreachable_note")).font(.subheadline)
                    if let s = model.schedule {
                        Divider()
                        let active = s.houses.filter { $0.count > 0 }
                        let countries = Set(active.map(\.country)).count
                        Text([P("n_houses", active.count), P("n_countries", countries), P("n_performances", s.performances.count)]
                            .joined(separator: " · "))
                            .font(.footnote)
                        Text(L("updated", formatUpdated(s.generated) ?? L("unknown"))).font(.footnote)
                    }
                    if !shop.purchased {
                        Divider()
                        Button(L("unlock_title")) { showUnlock = true }.fontWeight(.semibold)
                        Button(L("restore_purchase")) { Task { await shop.restore() } }
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20)
            }
            .sheet(isPresented: $showUnlock) { UnlockSheet() }
            .onAppear { UserDefaults.standard.set(true, forKey: guideShownKey) }
            .navigationTitle(L("guide_title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button(L("close")) { dismiss() } }
            }
        }
    }
}

// MARK: - Från datum

struct DateSheet: View {
    let current: Day?
    let onPick: (Day?) -> Void
    @State private var date: Date

    init(current: Day?, onPick: @escaping (Day?) -> Void) {
        self.current = current
        self.onPick = onPick
        _date = State(initialValue: (current ?? Day.today()).date(at: "12:00", in: .current) ?? Date())
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                DatePicker(L("date_title"), selection: $date, in: Calendar.current.startOfDay(for: Date())...,
                           displayedComponents: .date)
                    .datePickerStyle(.graphical)
                    .padding(.horizontal)
            }
            .navigationTitle(L("date_title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(L("from_today")) { onPick(nil) } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(L("date_show")) { onPick(Day(date: date, in: .current)) }.fontWeight(.semibold)
                }
            }
        }
        .environment(\.locale, appLocale)
        .presentationDetents([.large])
    }
}
