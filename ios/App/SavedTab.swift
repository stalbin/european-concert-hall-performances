import SwiftUI
import UIKit

/// Sparade föreställningar med val av påminnelse.
struct SavedTab: View {
    @Environment(AppModel.self) private var model
    @Environment(Favorites.self) private var favorites
    @Environment(LocationProvider.self) private var location
    @Environment(\.openURL) private var openURL
    @State private var calendarFor: Performance?

    var body: some View {
        @Bindable var fav = favorites
        NavigationStack {
            List {
                Section {
                    Picker(selection: $fav.reminder) {
                        ForEach(ReminderChoice.allCases) { Text($0.label).tag($0) }
                    } label: {
                        Label(L("reminder"), systemImage: "bell")
                    }
                    if favorites.notificationsDenied && favorites.reminder != .off {
                        Button(L("notifications_off")) {
                            if let u = URL(string: UIApplication.openNotificationSettingsURLString) { openURL(u) }
                        }
                        .font(.footnote)
                    }
                } footer: {
                    Text(L("saved_help"))
                }

                if favorites.upcoming.isEmpty {
                    Section {
                        VStack(spacing: 10) {
                            Image(systemName: "star").font(.largeTitle).foregroundStyle(Color.appPrimary)
                            Text(L("saved_empty_title")).font(.headline)
                            Text(L("saved_empty_text"))
                                .font(.subheadline).foregroundStyle(Color.appDim).multilineTextAlignment(.center)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 24)
                        .listRowBackground(Color.clear)
                    }
                } else {
                    Section(L("saved_upcoming")) {
                        ForEach(favorites.upcoming) { s in
                            let house = model.schedule?.houseById[s.performance.houseId]
                            PerformanceCard(p: s.performance, house: house,
                                            text: model.texts[s.performance.url],
                                            onOpen: { openLink(for: s.performance, house: house, tickets: $0, openURL: openURL) },
                                            onCalendar: { calendarFor = s.performance },
                                            distance: location.location.flatMap { model.distance(s.performance, from: $0) },
                                            showDate: true)
                                .listRowInsets(EdgeInsets(top: 4, leading: 12, bottom: 4, trailing: 12))
                                .listRowSeparator(.hidden)
                                .listRowBackground(Color.clear)
                                .swipeActions { Button(L("remove"), role: .destructive) { favorites.remove(s.id) } }
                        }
                    }
                }

                if !favorites.past.isEmpty {
                    Section {
                        ForEach(favorites.past) { s in
                            VStack(alignment: .leading, spacing: 2) {
                                Text(s.performance.title(for: appLang)).font(.subheadline)
                                Text([dayText(s.performance.date), s.houseName].filter { !$0.isEmpty }.joined(separator: " · "))
                                    .font(.caption).foregroundStyle(Color.appDim)
                            }
                            .swipeActions { Button(L("remove"), role: .destructive) { favorites.remove(s.id) } }
                        }
                    } header: {
                        HStack {
                            Text(L("saved_past"))
                            Spacer()
                            Button(L("saved_clear_past")) { favorites.removePast() }.font(.caption)
                        }
                    }
                }
            }
            .scrollContentBackground(.hidden)
            .background(Color.appBackground)
            .navigationTitle(L("tab_saved"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbarBackground(Color.appBar, for: .navigationBar)
            .toolbarBackground(.visible, for: .navigationBar)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .sheet(item: $calendarFor) { p in
                CalendarSheet(performance: p, house: model.schedule?.houseById[p.houseId]) { calendarFor = nil }
                    .ignoresSafeArea()
            }
        }
    }
}
