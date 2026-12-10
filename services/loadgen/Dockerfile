FROM golang:1.23-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /loadgen .

FROM alpine:3.20
COPY --from=build /loadgen /loadgen
CMD ["/loadgen"]
